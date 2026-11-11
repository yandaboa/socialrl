"""Per-step MFU for verl training logs, one definition for every run (run with the s3verl venv; needs verl 0.9.1).

  MFU_phase = FLOPs_phase / (phase_seconds * n_gpus * peak),  peak = 2.5e15 (MI355X dense bf16, as in verl 0.9.1)
  FLOPs come from verl 0.9.1's own estimator (FlopsCounter.estimate_flops, 6N fwd+bwd convention incl. the attention
  seqlen^2 term), evaluated on the step's T = perf/total_num_tokens split into N sequences of the step's mean length
  (prompt_length/mean + response_length/mean; per-sequence lengths are not logged, so the quadratic term is slightly low).
    F3 = fwd+bwd FLOPs of the batch, F1 = F3 / 3 (forward only)
    update        = F3 / timing_s/update_actor           (ppo_epochs = 1)
    old log-prob  = F1 / (timing_s/old_log_prob + early_logprob/time_during_gen when old log-probs run during generation)
    rollout       = F1 / timing_s/gen                    (useful-token MFU: ignores judge, MTP drafts, re-prefill)
    end-to-end    = 5 F1 / core step                      (1 rollout + 1 old-log-prob + 3 update)
    end-to-end wall = 5 F1 / (core step + validation and checkpointing amortized over the run's steps)
  core step = timing_s/step minus validation/checkpoint time when the trainer counts them inside the step.
  Caveats kept from verl's convention: the embedding lookup is counted as a matmul (overstates Qwen3.5 by ~12%);
  gradient checkpointing's extra forward is not counted.

Usage: python mfu.py LOG [--model qwen3_5_4b|qwen3_4b_base] [--gpus 4] [--steps A-B] [--json]
"""
import argparse, glob, json, re, statistics as st, sys
from functools import lru_cache

PEAK = 2.5e15
MODELS = {"qwen3_5_4b": "Qwen--Qwen3.5-4B", "qwen3_4b_base": "Qwen--Qwen3-4B-Base"}
KEYS = ["timing_s/gen", "timing_s/old_log_prob", "timing_s/update_actor", "timing_s/update_weights", "timing_s/step", "timing_s/testing",
        "timing_s/save_checkpoint", "early_logprob/time_during_gen", "perf/total_num_tokens", "prompt_length/mean", "response_length/mean", "perf/mfu/actor"]


def parse_log(path):
    steps = {}
    for l in open(path, errors="ignore"):
        m = re.search(r"step:(\d+) - ", l)
        if not m or "timing_s/step" not in l:
            continue
        d = {}
        for k in KEYS:
            mm = re.search(re.escape(k) + r":(?:np\.float64\()?([-0-9.e]+)", l)
            if mm:
                d[k] = float(mm[1])
        steps[int(m[1])] = d          # latest occurrence of a step wins (resumes append)
    return steps


@lru_cache(None)
def counter(model):
    from transformers import AutoConfig
    from verl.utils.flops_counter import FlopsCounter
    path = glob.glob(f"/workspace/hf_cache/hub/models--{MODELS[model]}/snapshots/*")
    return FlopsCounter(AutoConfig.from_pretrained(path[0]))


def fwdbwd_flops(model, T, mean_len):
    n = max(1, round(T / mean_len))
    seqs = [int(round(T / n))] * n
    achieved_tflops, _ = counter(model).estimate_flops(seqs, 1.0)
    return achieved_tflops * 1e12


def step_mfu(d, model, gpus, testing_inside_step, train_gpus=None):
    T, L = d["perf/total_num_tokens"], d["prompt_length/mean"] + d["response_length/mean"]
    F3 = fwdbwd_flops(model, T, L); F1 = F3 / 3; cap = gpus * PEAK
    tcap = (train_gpus or gpus) * PEAK   # separate_async: update / old log-probs run on the training GPUs only
    extra = (d.get("timing_s/testing", 0.0) if testing_inside_step else 0.0) + d.get("timing_s/save_checkpoint", 0.0)
    core = d["timing_s/step"] - extra
    return {"T": T, "flops_per_token_fwdbwd": F3 / T, "core_step": core,
            "update": F3 / (d["timing_s/update_actor"] * tcap),
            # with early old log-probs most of the pass runs inside generation: count that time too (it overlaps rollout)
            "old_log_prob": F1 / ((d["timing_s/old_log_prob"] + d.get("early_logprob/time_during_gen", 0.0)) * tcap),
            # separate_async: timing_s/gen is only the trainer's wait for samples, not rollout time -> not measurable from the log
            "rollout": F1 / (d["timing_s/gen"] * cap) if train_gpus is None else None, "e2e": 5 * F1 / (core * cap), "logged_actor": d.get("perf/mfu/actor"),
            "gen": d["timing_s/gen"], "olp": d["timing_s/old_log_prob"], "upd": d["timing_s/update_actor"], "sync": d.get("timing_s/update_weights"),
            "val_ckpt": d.get("timing_s/testing", 0.0) + d.get("timing_s/save_checkpoint", 0.0)}


def summarize(path, model="qwen3_5_4b", gpus=4, steps=None, testing_inside_step=None, train_gpus=None):
    S = parse_log(path)
    if steps:
        S = {k: v for k, v in S.items() if steps[0] <= k <= steps[1]}
    S = {k: v for k, v in S.items() if all(x in v for x in ["timing_s/gen", "timing_s/old_log_prob", "timing_s/update_actor", "perf/total_num_tokens", "prompt_length/mean"])}
    if not S:
        return None
    if testing_inside_step is None:  # old verl wraps validation inside the step timer
        tv = [v for v in S.values() if v.get("timing_s/testing")]
        testing_inside_step = bool(tv) and all(v["timing_s/step"] >= v["timing_s/testing"] + v["timing_s/gen"] for v in tv)
    rows = {k: step_mfu(v, model, gpus, testing_inside_step, train_gpus) for k, v in sorted(S.items())}
    m = lambda key: st.mean(r[key] for r in rows.values() if r[key] is not None) if any(r[key] is not None for r in rows.values()) else None
    core = m("core_step"); wall = core + sum(r["val_ckpt"] for r in rows.values()) / len(rows)
    F1 = m("T") * m("flops_per_token_fwdbwd") / 3
    return {"log": path, "steps": f"{min(rows)}-{max(rows)}", "n": len(rows), "T": m("T"), "core_step": core, "wall_step": wall,
            "gen": m("gen"), "olp": m("olp"), "upd": m("upd"), "sync": m("sync"),
            "mfu_rollout": m("rollout"), "mfu_old_log_prob": m("old_log_prob"), "mfu_update": m("update"), "mfu_e2e": m("e2e"),
            "mfu_e2e_wall": 5 * F1 / (wall * gpus * PEAK), "logged_mfu_actor": m("logged_actor"), "flops_per_token_fwdbwd": m("flops_per_token_fwdbwd"),
            "per_step": rows}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("log"); ap.add_argument("--model", default="qwen3_5_4b"); ap.add_argument("--gpus", type=int, default=4)
    ap.add_argument("--steps", default=None); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = summarize(a.log, a.model, a.gpus, tuple(map(int, a.steps.split("-"))) if a.steps else None)
    if a.json:
        print(json.dumps(r))
    else:
        r.pop("per_step")
        print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, indent=1))
