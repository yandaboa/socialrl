"""Compute old log-probs for finished prompt groups while the rest of the step is still generating (S3_EARLY_LOGPROB=1).

The v1 sync trainer waits in ReplayBuffer.sample(), polling TransferQueue until every prompt group of the step is
finished, then runs the trainer forward (compute_log_prob) over the whole batch.  Every poll now calls a hook; once
S3_EARLY_CHUNK (default 8) newly finished prompt groups have accumulated, the trainer runs the same compute_log_prob on
their trajectories and writes old_log_probs/entropy into TransferQueue.  _compute_old_log_prob then only computes the
remaining groups and logs the usual metrics over the full batch.  Weights are not touched between generation and this
point, so the values are identical to the stock path (same model, same kernels, same micro-batching code).
"""
RB = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/trainer/ppo/v1/replay_buffer.py"
TB = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/trainer/ppo/v1/trainer_base.py"

s = open(RB).read()
if "early_hook" not in s:
    old = "    def _wait_for_next_poll(self, partition_id: str, last_debug_time: float) -> float:\n        time.sleep(self.poll_interval)\n"
    assert s.count(old) == 1
    new = ("    def _wait_for_next_poll(self, partition_id: str, last_debug_time: float) -> float:\n"
           "        hook = getattr(self, \"early_hook\", None)  # [local patch] early old-log-prob computation\n"
           "        if hook is not None:\n"
           "            try:\n"
           "                hook(partition_id, set(self.finished_keys[partition_id]), dict(self.partitions[partition_id]))\n"
           "            except Exception:\n"
           "                logger.exception(\"early_hook failed\")\n"
           "        time.sleep(self.poll_interval)\n")
    s = s.replace(old, new, 1)
    open(RB, "w").write(s)

t = open(TB).read()
if "_early_logprob_hook" not in t:
    old = "        self.replay_buffer = self._build_replay_buffer()\n"
    assert t.count(old) == 1
    t = t.replace(old, old + (
        "        self._early_uids, self._early_keys, self._early_time, self._early_calls = set(), set(), 0.0, 0\n"
        "        if os.environ.get(\"S3_EARLY_LOGPROB\", \"0\") == \"1\":  # [local patch]\n"
        "            self.replay_buffer.early_hook = self._early_logprob_hook\n"), 1)

    anchor = "    def _compute_old_log_prob(self, batch: KVBatchMeta, metrics: dict) -> KVBatchMeta:\n"
    assert t.count(anchor) == 1
    methods = '''    def _run_old_log_prob(self, batch: KVBatchMeta) -> None:
        """[local patch] steps 1-2 of _compute_old_log_prob for a subset: trainer forward, write old_log_probs/entropy."""
        batch.extra_info.update(
            {"calculate_entropy": True, "compute_loss": False, "temperature": self.config.actor_rollout_ref.rollout.temperature}
        )
        output = self.actor_rollout_wg.compute_log_prob(batch)
        assert len(output) == len(batch)
        data = tq.kv_batch_get(keys=batch.keys, partition_id=batch.partition_id, select_fields=["entropy", "log_probs", "response_mask"])
        data["old_log_probs"] = response_from_nested(data.pop("log_probs"), data["response_mask"])
        data["entropy"] = response_from_nested(data.pop("entropy"), data["response_mask"])
        tq.kv_batch_put(keys=batch.keys, partition_id=batch.partition_id, fields=data.select("old_log_probs", "entropy"))

    def _early_logprob_hook(self, partition_id, finished_uids, partition) -> None:
        """[local patch] called from the replay buffer's poll loop while the step is still generating"""
        if partition_id != "train":
            return
        new = finished_uids - self._early_uids
        if len(new) < int(os.environ.get("S3_EARLY_CHUNK", "8")):
            return
        keys, tags = [], []
        for key, tag in partition.items():
            if key.split("_")[0] in new and key not in self._early_keys:
                keys.append(key)
                tags.append(tag)
        if not keys:
            return
        t0 = time.time()
        self._run_old_log_prob(KVBatchMeta(partition_id=partition_id, keys=keys, tags=tags))
        self._early_uids |= new
        self._early_keys |= set(keys)
        self._early_time += time.time() - t0
        self._early_calls += 1

'''
    t = t.replace(anchor, methods + anchor, 1)

    old_body = '''        # 1. compute log probs
        batch.extra_info.update(
            {
                "calculate_entropy": True,
                "compute_loss": False,
                "temperature": self.config.actor_rollout_ref.rollout.temperature,
            }
        )
        output: KVBatchMeta = self.actor_rollout_wg.compute_log_prob(batch)
        assert len(output) == len(batch)

        fields = ["entropy", "log_probs", "response_mask"]
        if self.config.actor_rollout_ref.rollout.calculate_log_probs:
            fields.extend(["responses", "rollout_log_probs"])
        data = tq.kv_batch_get(keys=batch.keys, partition_id=batch.partition_id, select_fields=fields)

        # 2. write old_log_probs and entropy back to TransferQueue
        data["old_log_probs"] = response_from_nested(data.pop("log_probs"), data["response_mask"])
        data["entropy"] = response_from_nested(data.pop("entropy"), data["response_mask"])
        batch = tq.kv_batch_put(
            keys=batch.keys, partition_id=batch.partition_id, fields=data.select("old_log_probs", "entropy")
        )
'''
    assert t.count(old_body) == 1, "old_log_prob body changed"
    new_body = '''        if os.environ.get("S3_EARLY_LOGPROB", "0") == "1":  # [local patch] only the groups not done early
            rest = [i for i, k in enumerate(batch.keys) if k not in self._early_keys]
            if rest:
                self._run_old_log_prob(
                    KVBatchMeta(partition_id=batch.partition_id, keys=[batch.keys[i] for i in rest], tags=[batch.tags[i] for i in rest])
                )
            metrics["early_logprob/frac_done_early"] = 1.0 - len(rest) / max(1, len(batch.keys))
            metrics["early_logprob/time_during_gen"] = self._early_time
            metrics["early_logprob/calls"] = self._early_calls
            self._early_uids, self._early_keys, self._early_time, self._early_calls = set(), set(), 0.0, 0
            fields = ["entropy", "old_log_probs", "response_mask"]
            if self.config.actor_rollout_ref.rollout.calculate_log_probs:
                fields.extend(["responses", "rollout_log_probs"])
            data = tq.kv_batch_get(keys=batch.keys, partition_id=batch.partition_id, select_fields=fields)
        else:
''' + "\n".join(("    " + l if l.strip() else l) for l in old_body.splitlines()) + "\n"
    t = t.replace(old_body, new_body, 1)
    if "\nimport time\n" not in t:
        t = t.replace("\nimport os\n", "\nimport os\nimport time\n", 1)
    assert "\nimport os" in t and "\nimport time" in t
    open(TB, "w").write(t)
print("early logprob patch ok")
