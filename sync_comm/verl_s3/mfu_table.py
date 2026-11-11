"""Running MFU table across runs/configs (see mfu.py for the definition). Append a RUNS entry for every new run.
Usage (s3verl venv, on mi355x-4): python mfu_table.py [OUT_JSON]   -> prints a markdown table, writes JSON."""
import json, os, sys, time
from mfu import summarize

C = "/workspace/ckpt"; R = "/workspace/s3verl/repro_logs"
RUNS = [  # (label, change, log, model, steps or None)
    ("repro · Poly-EPO, Qwen3-4B-Base, no aiter", "baseline repro (verl fork, 1024 gens/step, ~1.4k tok)", f"{R}/train_polyepo_qwen3_4b_noaiter.log", "qwen3_4b_base", (351, 850)),
    ("repro · Poly-EPO, Qwen3-4B-Base, aiter", "repro with aiter attention in the trainer", f"{R}/train_polyepo_qwen3_4b.log", "qwen3_4b_base", (526, 850)),
    ("s3verl 1-20", "first verl port of the s3 harness (one request per 1024-token piece, 1 judge, FSDP 32k)", f"{C}/s3verl/train_steps1-20.log", "qwen3_5_4b", (1, 20)),
    ("s3verl_fast", "+ streamed pieces, aiter unified attn, MTP x2, 4 judge replicas, fla conv, fused log-prob, 64k micro-batches", f"{C}/s3verl_fast/train.log", "qwen3_5_4b", None),
    ("s3verl_fast2", "variant: single judge on GPU0 + torch.compile actor (slower)", f"{C}/s3verl_fast2/train.log", "qwen3_5_4b", None),
    ("s3verl_fast3", "fast recipe, clean rerun (orphan processes removed)", f"{C}/s3verl_fast3/train.log", "qwen3_5_4b", None),
    ("s3verl_fast5", "+ early final answers for spent agents, judge prefill chunk 8k", f"{C}/s3verl_fast5/train.log", "qwen3_5_4b", None),
    ("s3verl_fast6", "variant: no grad checkpointing, 16k micro-batches", f"{C}/s3verl_fast6/train.log", "qwen3_5_4b", None),
    ("s3verl_fast7", "variant: FSDP NO_SHARD + no_sync, no grad checkpointing, 16k", f"{C}/s3verl_fast7/train.log", "qwen3_5_4b", None),
    ("s3verl 21-260", "fast recipe + vLLM kept resident (free_cache_engine=False), resumed from step 20", f"{C}/s3verl/train.log", "qwen3_5_4b", (21, 260)),
    ("ab_A 262-264", "A/B baseline from step-260 checkpoint", f"{C}/s3verl_ab_A/train.log", "qwen3_5_4b", (262, 264)),
    ("ab_B 262-264", "+ early old log-probs during generation, pinned weight push", f"{C}/s3verl_ab_B/train.log", "qwen3_5_4b", (262, 264)),
    ("mode colocate_async 262-265", "MODE=colocate_async: 2 batches in flight, train on the first 64 finished teams, partial rollouts", f"{C}/s3verl_mode_colo/train.log", "qwen3_5_4b", (262, 265)),
    ("mode separate_async 2+2, 2-5", "MODE=separate_async: 2 training + 2 rollout GPUs, hostshm weight sync (from the step-260 HF export)", f"{C}/s3verl_mode_sep22/train.log", "qwen3_5_4b", (2, 5), 2),
]

DATES = {"s3verl 1-20": "2026-11-08", "repro · Poly-EPO, Qwen3-4B-Base, no aiter": "2026-11-02", "repro · Poly-EPO, Qwen3-4B-Base, aiter": "2026-10-30"}  # run dates (logs were copied later)
rows = []
for label, change, log, model, steps, *tg in RUNS:   # optional 6th field: training GPUs (separate_async)
    if not os.path.exists(log):
        continue
    r = summarize(log, model, 4, steps, train_gpus=tg[0] if tg else None)
    if not r:
        continue
    r.pop("per_step")
    r.update(label=label, change=change, model=model, date=DATES.get(label) or time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(log))))
    rows.append(r)
pct = lambda v: f"{100 * v:.1f}%" if v is not None else "–"
print("| run | date | change | steps | s/step (core / wall) | tokens/step | rollout | old log-prob | update | e2e | e2e wall | logged actor |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    print(f"| {r['label']} | {r['date']} | {r['change']} | {r['steps']} | {r['core_step']:.0f} / {r['wall_step']:.0f} | {r['T'] / 1e6:.2f}M | {pct(r['mfu_rollout'])} | "
          f"{pct(r['mfu_old_log_prob'])} | {pct(r['mfu_update'])} | {pct(r['mfu_e2e'])} | {pct(r['mfu_e2e_wall'])} | {pct(r['logged_mfu_actor'])} |")
if len(sys.argv) > 1:
    json.dump(rows, open(sys.argv[1], "w"), indent=1)
