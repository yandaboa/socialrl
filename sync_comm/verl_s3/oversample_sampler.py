"""Dynamic sampling by oversampling, for the sync verl 0.9.1 v1 trainer (a custom replay buffer, no verl patch).

Every training step rolls out S3_OVERSAMPLE problems at once instead of the train batch size, drops the problems whose
filter metric is identical for every trajectory, and trains on train-batch-size of the rest:

  rolled out   S3_OVERSAMPLE problems x teams per problem x agents           (default 14 x 8 x 4)
  dropped      problems where S3_FILTER_METRIC is the same for all teams. Default `own_score`: the arm's team score before the
               length discount (s3_agent_loop.py), so only problems where length would be the only source of advantage are dropped.
               `any_correct` drops every problem where all teams fail or all teams have a correct agent (the Dec 8 2026 runs)
  trained on   the first train_batch_size problems that are left (8); the surplus is discarded, never kept for a later step
  short step   if fewer than train_batch_size are left once everything has finished, 2 new problems per missing one are
               rolled out (a second wave; rare when S3_OVERSAMPLE is large enough)

verl's own filter (algorithm.filter_groups) starts with exactly the train batch and refills as groups are rejected, which
costs a second full-length rollout wave in most steps; here the spare problems run alongside the first wave.

Enable from run_verl_s3.sh with OVERSAMPLE=14 (sets data.gen_batch_size=1 and trainer.v1.sampler.custom_sampler.*).
Each step appends one line to $S3_LOG_DIR/oversample.jsonl: what was rolled out, dropped (low = all teams score 0, high = tied above 0), kept.
teams/train_teams.jsonl still has every rolled-out team; join on problem_uid with the `kept` list to get the trained-on ones.
"""
import json
import os
import time

from verl.trainer.ppo.v1.replay_buffer import ReplayBuffer, _accumulate_eviction_metrics
from verl.utils.skip import SkipManager

OVERSAMPLE = int(os.environ.get("S3_OVERSAMPLE", "14"))
METRIC = os.environ.get("S3_FILTER_METRIC", "own_score")
LOG_DIR = os.environ.get("S3_LOG_DIR", "")


class OversampleBuffer(ReplayBuffer):
    def __init__(self, **kw):
        super().__init__(**kw, filter_groups_metric=METRIC, gen_batch_size=1, max_inflight_gen_batches=1)
        print(f"[oversample] rolling out {OVERSAMPLE} problems per step, dropping groups with identical {METRIC!r}", flush=True)

    @SkipManager.annotate_tq(role="rollout_tq", phase="sample")
    def sample(self, global_steps: int, partition_id: str, batch_size: int):
        if partition_id == "val":
            return super().sample(global_steps, partition_id, batch_size)
        t0 = time.time()
        extra = max(0, OVERSAMPLE - batch_size)          # the trainer has already submitted batch_size prompts for this step
        if extra:
            self.refill_fn(extra)
        rolled, waves, last_debug = batch_size + extra, 1, time.time()
        metrics: dict = {}
        dropped: dict[str, float] = {}                   # uid -> the metric value all its trajectories share
        failed: set[str] = set()
        while True:
            self._sync_metadata_from_transfer_queue()
            reasons = self._terminal_eviction_reasons(global_steps, partition_id)
            cache = self._dapo_classification_cache[partition_id]
            dropped.update({uid: cache[uid] for uid in reasons[1]})
            evicted, stale_count, _, m = self._evict_terminal_groups(global_steps, partition_id, reasons)
            if evicted:
                _accumulate_eviction_metrics(metrics, m, stale_count)
            no_data = self.failure_keys[partition_id] - {key.split("_")[0] for key in self.partitions[partition_id]}
            if no_data:                                    # a rollout that died without trajectories cannot be trained on
                failed |= no_data
                self._clear_groups(partition_id, no_data)
            sampleable = self._sampleable_terminal_keys(partition_id, reasons) - no_data
            inflight = len(self.pending_keys[partition_id]) + len(self.running_keys[partition_id])
            if inflight == 0:
                if len(sampleable) >= batch_size:
                    selected, snapshot, _ = self._select_prompt_uids(partition_id, sampleable, batch_size)
                    surplus = sampleable - set(selected)
                    if surplus:
                        self._clear_groups(partition_id, surplus)
                        key = f"{self._metrics_prefix(partition_id)}/filter_groups/discarded_surplus_samples"
                        metrics[key] = metrics.get(key, 0) + len(surplus)
                    break
                n = 2 * (batch_size - len(sampleable))     # not enough mixed problems: a second wave
                self.refill_fn(n)
                rolled += n
                waves += 1
                continue
            last_debug = self._wait_for_next_poll(partition_id, last_debug)

        if LOG_DIR:
            os.makedirs(LOG_DIR, exist_ok=True)
            vals = list(dropped.values())
            with open(os.path.join(LOG_DIR, "oversample.jsonl"), "a") as f:
                f.write(json.dumps({"step": int(global_steps), "metric": METRIC, "rolled": rolled, "waves": waves, "kept": list(selected),
                                    "dropped_low": sum(v <= 0 for v in vals), "dropped_high": sum(v > 0 for v in vals), "dropped": dropped,
                                    "surplus": sorted(surplus), "failed": sorted(failed), "wait_s": round(time.time() - t0, 1)}) + "\n")
        return self._materialize_batch(partition_id, selected, snapshot), metrics
