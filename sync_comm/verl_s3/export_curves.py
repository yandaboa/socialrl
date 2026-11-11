"""Per-step curves of a verl s3 run -> JSON (for the report page).
Usage: python export_curves.py OUT_DIR OUT_JSON
train: team metrics by training step (rollouts of step s = policy version s-1), verl timings by step (train.log, appended
across resumes; the latest occurrence of a step wins). val: team metrics by policy version (eval after v updates)."""
import collections, json, os, re, sys

out, dst = sys.argv[1], sys.argv[2]
KEYS = ["acc", "clusters", "set_score", "sends", "recv", "pushes", "stop", "gen_tokens", "t_rollout", "t_judge", "deg100"]
TIM = ["timing_s/step", "timing_s/gen", "timing_s/old_log_prob", "timing_s/update_actor", "timing_s/update_weights",
       "training/rollout_probs_diff_mean", "actor/pg_clipfrac", "actor/ppo_kl", "actor/grad_norm", "response_length/mean"]

timing = {}
for l in open(os.path.join(out, "train.log"), errors="ignore"):
    m = re.search(r"step:(\d+) -", l)
    if m and "timing_s/step" in l:
        d = {}
        for k in TIM:
            mm = re.search(re.escape(k) + r":(?:np\.float64\()?([-0-9.e]+)", l)
            if mm:
                d[k.split("/")[-1]] = float(mm[1])
        timing[int(m[1])] = d


def agg(path, train):
    by = collections.defaultdict(list)
    if not os.path.exists(path):
        return {}
    for l in open(path):
        r = json.loads(l)
        v = max(r["step"], 0)
        by[v + 1 if train else v].append(r)
    res = {}
    for s, rs in sorted(by.items()):
        d = {"teams": len(rs)}
        for k in KEYS:
            xs = [r[k] for r in rs if r.get(k) is not None]
            if xs:
                d[k] = sum(xs) / len(xs)
        d["pass8"] = sum(r["acc"] > 0 for r in rs) / len(rs)
        sp = [r for r in rs if r.get("spec_draft")]
        if sp:
            d["mtp_accept_cum"] = max(r["spec_acc"] for r in sp) / max(r["spec_draft"] for r in sp)
        res[s] = d
    return res


train = agg(os.path.join(out, "teams", "train_teams.jsonl"), True)
try:  # per-step MFU (mfu.py; needs verl 0.9.1)
    from mfu import summarize as _mfu
    _m = _mfu(os.path.join(out, "train.log"))
    for s, r in (_m or {}).get("per_step", {}).items():
        if s in train:
            train[s].update({f"mfu_{k}": r[k] for k in ("rollout", "old_log_prob", "update", "e2e")})
except ImportError:
    pass
for s, d in train.items():
    d.update(timing.get(s, {}))
val = agg(os.path.join(out, "teams", "val_teams.jsonl"), False)
json.dump({"train": train, "val": val}, open(dst, "w"), indent=0)
print(f"train steps {min(train) if train else None}..{max(train) if train else None}, val at {sorted(val)}")
