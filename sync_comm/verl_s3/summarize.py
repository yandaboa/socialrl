"""Per-step team metrics of a verl s3 run (teams/{train,val}_teams.jsonl) + verl step timings from train.log.
Usage: python summarize.py [OUT_DIR]   (default /workspace/ckpt/s3verl)"""
import collections, json, os, re, sys
out = sys.argv[1] if len(sys.argv) > 1 else "/workspace/ckpt/s3verl"
keys = ["acc", "clusters", "set_score", "sends", "recv", "stop", "gen_tokens", "t_rollout", "t_judge"]
timing = {}
for l in open(os.path.join(out, "train.log"), errors="ignore"):
    m = re.search(r"step:(\d+) -", l)
    if m and "timing_s/step" in l:
        g = lambda k: float(re.search(re.escape(k) + r":(?:np\.float64\()?([-0-9.e]+)", l)[1])
        timing[int(m[1])] = {k.split("/")[-1]: g(k) for k in ["timing_s/step", "timing_s/gen", "timing_s/old_log_prob", "timing_s/update_actor", "timing_s/update_weights"]}
for kind in ("val", "train"):
    f = os.path.join(out, "teams", f"{kind}_teams.jsonl")
    if not os.path.exists(f):
        continue
    by = collections.defaultdict(list)
    for l in open(f):
        r = json.loads(l)
        v = max(r["step"], 0)            # policy version (#updates) that produced the team; -1 = initial weights
        by[v + 1 if kind == "train" else v].append(r)   # train: rollouts of step v+1; val: eval after v updates
    print(f"== {kind}: step teams " + " ".join(keys) + ("  | step_s gen oldlp update" if kind == "train" else ""))
    for s in sorted(by):
        rs = by[s]
        row = f"{s:>4} {len(rs):>4} " + " ".join(f"{sum(r[k] for r in rs) / len(rs):.3f}" for k in keys)
        if kind == "train" and s in timing:
            t = timing[s]; row += f"  | {t['step']:.0f} {t['gen']:.0f} {t['old_log_prob']:.0f} {t['update_actor']:.0f}"
        print(row)

# per-run MFU (definition in mfu.py); needs verl 0.9.1, i.e. run with the s3verl venv's python
try:
    from mfu import summarize as _mfu
    m = _mfu(os.path.join(out, "train.log"))
    if m:
        p = lambda k: f"{100 * m[k]:.1f}%"
        print(f"== MFU (steps {m['steps']}, mean): rollout {p('mfu_rollout')}  old-log-prob {p('mfu_old_log_prob')}  update {p('mfu_update')}  "
              f"e2e {p('mfu_e2e')}  e2e-wall {p('mfu_e2e_wall')}  | {m['core_step']:.0f} s/step, {m['T'] / 1e6:.2f}M tok/step")
except ImportError:
    print("== MFU: run with /workspace/s3verl/venv/bin/python to include MFU")
