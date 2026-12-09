"""Difficulty index of the RL training problems: a per-problem counter, not a second dataset.

  python difficulty_index.py build [LO HI]              counts -> data/rl/train_difficulty_index.json  (default band 1 2)
  python difficulty_index.py apply IN.parquet OUT.parquet [INDEX.json]   keep the in-band rows of a run's own copy
  python difficulty_index.py val IN_VAL.parquet OUT.parquet [INDEX.json]  add the held-out Polaris problems of the band to a run's evaluation set
                                                          (HELDOUT=all in the environment: all 300 held-out problems)

The counter is the number of correct answers out of 4 independent single agents (base model, plain prompt, no message board:
gen_teams.py --no-comm 1) on a random sample of data/rl/train.parquet, from runs/difficulty/base_nocomm_train*.jsonl
(runs/difficulty/run.sh on the local GPUs; a pod run over other slices of the same shuffled list). A problem is in the band when LO <= n_correct <= HI. The band is calibrated on the 300 held-out
Polaris problems, where the same base-model count and the post-SFT team outcome are both known (runs/pod/eval): the index
stores that table, the team success rate it predicts for the band, and a direct check (post-SFT teams run on a sample of in-band
training problems, runs/difficulty/check.sh). Problems without a count are not selected.
`apply` is what ops/rl_start.sh runs when DIFFICULTY_INDEX is set: it filters the copy of train.parquet in the run directory.
"""
import collections, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "data", "rl", "train_difficulty_index.json")
COUNTS = os.path.join(HERE, "runs", "difficulty", "base_nocomm_train*.jsonl")     # local 4090 run + the MI355X pod's slices
ORDER = os.path.join(HERE, "runs", "difficulty", "train_order.jsonl")
CHECK = os.path.join(HERE, "runs", "difficulty", "sft_team_band.jsonl")
CAL_BASE = os.path.join(HERE, "runs", "pod", "eval", "base_eos", "nocomm_polaris_test.jsonl")
CAL_TEAM = os.path.join(HERE, "runs", "pod", "eval", "r1_u45", "plain_polaris_test.jsonl")
N = 4


def n_correct(path):
    return {d["id"]: sum(int(a["correct"]) for a in d["agents"]) for d in map(json.loads, open(path))}


def calibration():
    """Post-SFT team outcome on the held-out Polaris problems, by the base model's count on the same problem."""
    base, team = n_correct(CAL_BASE), n_correct(CAL_TEAM)
    by = collections.defaultdict(list)
    for i in base:
        if i in team: by[base[i]].append(team[i])
    return [{"base_correct": k, "problems": len(v), "team_any_correct": round(sum(x > 0 for x in v) / len(v), 3),
             "team_agent_accuracy": round(sum(v) / (N * len(v)), 3)} for k, v in sorted(by.items())]


def direct_check(k):
    """Post-SFT teams run directly on a sample of in-band training problems (runs/difficulty/check.sh), by the base count."""
    if not os.path.exists(CHECK): return None
    by = collections.defaultdict(list)
    for d in map(json.loads, open(CHECK)): by[k[d["id"]]].append(sum(int(a["correct"]) for a in d["agents"]))
    rate = lambda v: {"teams": len(v), "team_any_correct": round(sum(x > 0 for x in v) / len(v), 3), "team_agent_accuracy": round(sum(v) / (N * len(v)), 3)}
    return {"what": "post-SFT (update 45) teams of 4 with the message board, 2 teams per problem, on in-band training problems",
            "all": rate([x for v in by.values() for x in v]), "by_base_correct": {str(c): rate(v) for c, v in sorted(by.items())}}


def build(lo, hi):
    row = {json.loads(l)["id"]: json.loads(l)["row"] for l in open(ORDER)}
    k = {}
    for f in sorted(glob.glob(COUNTS)): k.update(n_correct(f))
    cal = calibration()
    probs = sorted([row[i], int(i.split("/")[1]), c, N] for i, c in k.items())
    dist = [sum(1 for p in probs if p[2] == j) for j in range(N + 1)]
    sel = [p for p in probs if lo <= p[2] <= hi]
    pred = lambda key: sum(dist[c["base_correct"]] * c[key] for c in cal if lo <= c["base_correct"] <= hi) / max(1, len(sel))
    cal_n = sum(c["problems"] for c in cal if lo <= c["base_correct"] <= hi)
    out = {"about": "Per-problem counter for data/rl/train.parquet: correct answers out of 4 independent single agents of the base model "
                    "(plain prompt, no message board, 6,144-token allowance). A problem is selected when min_correct <= n_correct <= max_correct. "
                    "Rows without a count were not evaluated and are not selected.",
           "dataset": "data/rl/train.parquet (45,291 Polaris problems; `row` is the row number, `polaris_index` its extra_info.index)",
           "model": "Qwen/Qwen3.5-4B-Base with the two-EOS generation_config.json",
           "rule": {"min_correct": lo, "max_correct": hi, "of": N},
           "evaluated": len(probs), "selected": len(sel), "count_distribution": dist,
           "predicted": {"team_any_correct": round(pred("team_any_correct"), 3), "team_agent_accuracy": round(pred("team_agent_accuracy"), 3),
                         "basis": f"post-SFT (update 45) teams on the {cal_n} held-out Polaris problems with the same base counts, weighted by this sample's counts"},
           "direct_check": direct_check(k), "calibration_polaris_test": cal,
           "heldout_band": sorted(i for i, c in n_correct(CAL_BASE).items() if lo <= c <= hi),   # ids of data/polaris_test.jsonl in the band
           "heldout_counts": dict(sorted(n_correct(CAL_BASE).items())),                           # the same count for all 300 held-out problems
           "columns": ["row", "polaris_index", "n_correct", "n_samples"], "problems": probs}
    with open(INDEX, "w") as f:
        f.write(json.dumps({k_: v for k_, v in out.items() if k_ != "problems"}, indent=1)[:-2] + ',\n "problems": [\n'
                + ",\n".join("  " + json.dumps(p) for p in probs) + "\n ]\n}\n")
    print(f"evaluated {len(probs)}  counts 0..{N}: {dist}  band {lo}-{hi}: {len(sel)} problems ({len(sel) / len(probs):.0%})")
    print(f"predicted post-SFT team any-correct in the band {out['predicted']['team_any_correct']}, agent accuracy {out['predicted']['team_agent_accuracy']}")
    if out["direct_check"]: print("direct check with post-SFT teams:", out["direct_check"]["all"], out["direct_check"]["by_base_correct"])
    for c in cal: print("  calibration", c)
    print("->", INDEX)


def apply(src, dst, index=INDEX):
    import pandas as pd
    ix = json.load(open(index)); lo, hi = ix["rule"]["min_correct"], ix["rule"]["max_correct"]
    lo, hi = int(os.environ.get("DIFFICULTY_LO", lo)), int(os.environ.get("DIFFICULTY_HI", hi))
    d = pd.read_parquet(src)
    keep = [r for r, pi, c, _ in ix["problems"] if lo <= c <= hi]
    assert all(int(d.iloc[r]["extra_info"]["index"]) == pi for r, pi, c, _ in ix["problems"] if lo <= c <= hi), "index does not match this parquet"
    d.iloc[keep].reset_index(drop=True).to_parquet(dst)
    print(f"difficulty band {lo}-{hi} of {N}: kept {len(keep)} of {len(d)} problems -> {dst}")


def val(src, dst, index=INDEX):
    """The trainer's evaluation set plus the held-out Polaris problems of the band (data_source polaris_heldout); HELDOUT=all: all 300."""
    import pandas as pd
    ix = json.load(open(index)); ids = set(ix["heldout_counts"] if os.environ.get("HELDOUT") == "all" else ix["heldout_band"])
    v = pd.read_parquet(src); v = v[v["data_source"] != "polaris_heldout"]
    rows = [{"data_source": "polaris_heldout", "prompt": [{"role": "user", "content": d["problem"]}], "agent_name": v.iloc[0]["agent_name"], "ability": "math",
             "reward_model": {"style": "rule", "ground_truth": d["answer"]}, "extra_info": {"problem": d["problem"], "answer": d["answer"], "index": int(d["id"].split("/")[1])}}
            for d in map(json.loads, open(os.path.join(HERE, "data", "polaris_test.jsonl"))) if d["id"] in ids]
    assert len(rows) == len(ids), "held-out problems missing from data/polaris_test.jsonl"
    out = pd.concat([v, pd.DataFrame(rows)], ignore_index=True); out.to_parquet(dst)
    print(f"evaluation set: {len(v)} + {len(rows)} held-out Polaris problems ({'all' if os.environ.get('HELDOUT') == 'all' else 'band'}) -> {dst}")


if __name__ == "__main__":
    if sys.argv[1] == "build": build(*(map(int, sys.argv[2:4]) if len(sys.argv) > 3 else (1, 2)))
    elif sys.argv[1] == "apply": apply(*sys.argv[2:5])
    elif sys.argv[1] == "val": val(*sys.argv[2:5])
    else: sys.exit(__doc__)
