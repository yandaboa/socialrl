"""Tables for a set of math RL runs, any number of arms side by side.

  python3 rl_report.py [--logs ROOT] RUN[:LABEL[:OFFLINE.jsonl]] ...        (ROOT default ~/models/s3math_rl/logs)

  python3 rl_report.py s3m_any_f1:"normal MARL" s3m_acc_f1:"average success" s3m_poly_f1:diversity

Reads ROOT/<run>/{train.log, teams/train_teams.jsonl, teams/val_teams.jsonl, teams/oversample.jsonl, teams/samples/val_step*.json}
(what ops/rl_rescue.sh pulls). Every cell of a side-by-side table lists the arms in the order given, separated by " / ".

Approach count of an evaluation team = distinct approaches among its correct solutions (0 to 4), from the judge that ran in training
(JUDGE=1), or from OFFLINE.jsonl (rl_diversity.py output) for an arm trained without the judge. A team with no correct agent counts 0,
so the tables give the count over teams with at least one correct agent and the share of teams with two or more.
Held-out Polaris problems are split by the base model's count (data/rl/train_difficulty_index.json, heldout_counts).
"""
import collections, glob, hashlib, json, os, re, statistics as S, sys

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]; L = os.path.expanduser("~/models/s3math_rl/logs")
if args[:1] == ["--logs"]: L = os.path.expanduser(args[1]); args = args[2:]
if not args: sys.exit(__doc__)
RUNS = [(a.split(":") + [None, None])[:3] for a in args]
RUNS = [(r, lab or r, off) for r, lab, off in RUNS]
nan = float("nan")
m = lambda xs: S.mean(xs) if xs else nan
f = lambda x, n=2: "–" if x != x else f"{x:.{n}f}"
ok = lambda xs: [x for x in xs if x == x]
h = lambda t: hashlib.md5(t.encode()).hexdigest()[:12]


def rows(path):
    return [json.loads(l) for l in open(path)] if path and os.path.exists(path) else []


# held-out Polaris problems: problem text -> base model's count of correct single agents (0..4)
ix = json.load(open(os.path.join(HERE, "data", "rl", "train_difficulty_index.json"))).get("heldout_counts", {})
BASE = {h(d["problem"]): ix[d["id"]] for d in rows(os.path.join(HERE, "data", "polaris_test.jsonl")) if d["id"] in ix}
SETS = [("MATH-500", lambda x: x["src"] == "math_500"), ("held-out Polaris, all", lambda x: x["src"] == "polaris_heldout"),
        ("held-out Polaris, base count 0 of 4 (hard)", lambda x: x["src"] == "polaris_heldout" and x["base"] == 0),
        ("held-out Polaris, base count 1–2 of 4 (medium)", lambda x: x["src"] == "polaris_heldout" and x["base"] in (1, 2)),
        ("held-out Polaris, base count 3–4 of 4 (easy)", lambda x: x["src"] == "polaris_heldout" and x["base"] in (3, 4))]

V, TR, OS, TM = {}, {}, {}, {}
for run, lab, off in RUNS:
    d0 = f"{L}/{run}"
    if not os.path.exists(f"{d0}/teams/val_teams.jsonl"): sys.exit(f"missing {d0}/teams/val_teams.jsonl")
    pid = {}                                             # (step, uid) -> problem; uids are new at every evaluation
    for fn in glob.glob(f"{d0}/teams/samples/val_step*.json"):
        t = json.load(open(fn)); pid[(t["step"], t["uid"])] = h(t["problem"])
    off = off or os.path.join(HERE, "runs", "rl_div", f"{run}_val.jsonl")
    offc = {(d["step"], d["uid"]): len({c for c, k in zip(d["clusters"], d["correct"]) if k and c != 100}) for d in rows(off) if not d["judge_fail"]}
    by = collections.defaultdict(list)
    for d in rows(f"{d0}/teams/val_teams.jsonl"):
        p = pid.get((d["step"], d["uid"]), d["uid"])
        cc = offc.get((d["step"], d["uid"]), nan) if offc else (d["clusters_correct"] if d.get("judged") else nan)
        by[d["step"]].append({"src": d.get("data_source", "math_500"), "base": BASE.get(p), "pid": p, "any": d["any_correct"], "acc": d["acc"], "n": round(4 * d["acc"]),
                              "cc": cc, "cc2": float(cc >= 2) if cc == cc else nan, "tok": d["gen_tokens"], "stop": d["stop"]})
    V[run] = by
    TR[run] = rows(f"{d0}/teams/train_teams.jsonl"); OS[run] = rows(f"{d0}/teams/oversample.jsonl")
    TM[run] = {}
    for mm in re.finditer(r"step:(\d+) - (.*)", open(f"{d0}/train.log", errors="ignore").read() if os.path.exists(f"{d0}/train.log") else ""):
        d = dict(re.findall(r"([\w/\-]+):(?:np\.\w+\()?(-?[\d.]+(?:[eE][-+]?\d+)?)", mm.group(2)))
        if "timing_s/step" in d: TM[run][int(mm.group(1))] = float(d["timing_s/step"])

print("Arms, in the order of every cell: " + " / ".join(lab for _, lab, _ in RUNS))

# ---- training and sampling -------------------------------------------------------------------------------------------------
print("\n## Training\n\n| arm | steps | s/step | problems rolled out per step | dropped: all teams score 0 | dropped: tied above 0 | steps with a second wave |\n|---|---|---|---|---|---|---|")
for run, lab, _ in RUNS:
    o = OS[run]; n = sum(x["rolled"] for x in o)
    print(f"| {lab} | {len(TM[run])} | {m(list(TM[run].values())):.0f} | " + (f"{n / len(o):.1f} | {sum(x['dropped_low'] for x in o) / n:.1%} | {sum(x['dropped_high'] for x in o) / n:.1%} | {sum(x['waves'] > 1 for x in o)} |" if o else "no oversampling | – | – | – |"))
print("\nPer 50 steps: all rolled-out teams, then the teams trained on.\n\n| arm | steps | rolled out: team any-correct | agent accuracy | trained on: team any-correct | agent accuracy | team score | tokens/agent | ended in allowance | teams with 2+ distinct correct approaches |\n|---|---|---|---|---|---|---|---|---|---|")
for run, lab, _ in RUNS:
    kept = {u for d in OS[run] for u in d["kept"]} if OS[run] else None
    w = collections.defaultdict(list)
    for d in TR[run]: w[d["step"] // 50].append(d)
    for a, g in sorted(w.items()):
        k = [x for x in g if kept is None or x.get("problem_uid") in kept]
        print(f"| {lab} | {a * 50}–{a * 50 + 49} | {f(m([x['any_correct'] for x in g]))} | {f(m([x['acc'] for x in g]))} | {f(m([x['any_correct'] for x in k]))} | {f(m([x['acc'] for x in k]))} | {f(m([x['team_reward'] for x in k]), 3)} "
              f"| {m([x['gen_tokens'] for x in k]) if k else nan:.0f} | {f(m([x['stop'] for x in k]))} | {f(m([float(x['clusters_correct'] >= 2) for x in k if x.get('judged')]))} |")

# ---- evaluation, side by side -----------------------------------------------------------------------------------------------
steps = sorted(set().union(*[set(V[r]) for r, _, _ in RUNS]))
common = [s for s in steps if all(s in V[r] for r, _, _ in RUNS)]
for name, sel in SETS:
    G = {(r, s): [x for x in V[r].get(s, []) if sel(x)] for r, _, _ in RUNS for s in steps}
    if not any(G.values()): continue
    n = max(len(g) for g in G.values())
    print(f"\n## Evaluation on {name} ({n} problems, one team each)\n")
    print("| step | team any-correct | correct agents per team (of 4) | distinct correct approaches, teams with 1+ correct | teams with 2+ distinct correct approaches | tokens/agent | ended in allowance |\n|---|---|---|---|---|---|---|")
    for s in steps:
        c = lambda fn, nd=2: " / ".join(f(fn(G[(r, s)]), nd) if G[(r, s)] else "–" for r, _, _ in RUNS)
        print(f"| {s} | {c(lambda g: m([x['any'] for x in g]), 3)} | {c(lambda g: m([x['n'] for x in g]))} | {c(lambda g: m(ok([x['cc'] for x in g if x['n'] >= 1])))} | {c(lambda g: m(ok([x['cc2'] for x in g])))} "
              f"| {c(lambda g: m([x['tok'] for x in g]), 0)} | {c(lambda g: m([x['stop'] for x in g]))} |")
    late = [s for s in common if s >= 0.5 * max(common)] if common else []
    if len(RUNS) < 2 or not late or name.startswith("held-out Polaris, base"): continue
    print(f"\nSteps {late[0]}–{late[-1]} pooled ({len(late)} evaluations per arm), paired by problem; ± = standard error over problems (evaluation noise only, not seed-to-seed variation):\n")
    for i in range(len(RUNS)):
        for j in range(i + 1, len(RUNS)):
            (ra, la, _), (rb, lb, _) = RUNS[i], RUNS[j]; out = []
            for k, lab_, nd in (("any", "team any-correct", 3), ("acc", "agent accuracy", 3), ("cc2", "teams with 2+ distinct correct approaches", 3), ("tok", "tokens/agent", 0)):
                per = {}
                for r in (ra, rb):
                    for s in late:
                        if k == "cc2" and not (ok([x["cc2"] for x in G[(ra, s)]]) and ok([x["cc2"] for x in G[(rb, s)]])): continue      # a step one arm has no count for
                        for x in G[(r, s)]:
                            if x[k] == x[k]: per.setdefault(x["pid"], {}).setdefault(r, []).append(x[k])
                d = [m(v[rb]) - m(v[ra]) for v in per.values() if ra in v and rb in v]
                if len(d) > 1: out.append(f"{lab_} {m(d):+.{nd}f} ± {S.stdev(d) / len(d) ** 0.5:.{nd}f}")
            print(f"- {lb} minus {la}: " + "; ".join(out))
