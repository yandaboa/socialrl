"""Tables for the Dec 8 2026 overnight runs (difficulty band + oversampling): average-success arm vs diversity arm.

  python3 overnight_report.py [LOG_ROOT]        (default ~/models/s3math_rl/logs)

Reads logs/<run>/{train.log, teams/train_teams.jsonl, teams/val_teams.jsonl, teams/oversample.jsonl} of
  s3m_acc_os_s1   team score acc_len  = average success rate of the 4 agents x length discount
  s3m_poly_os_s1  team score poly_len = average success rate x distinct approaches among the correct solutions / 4 x length discount
Both: SFT update 45, seed 1, training problems from the difficulty band, 14 problems rolled out per step and 8 trained on
(problems where all 8 teams fail or all succeed are dropped), evaluation every 10 steps on MATH-500 (100) and on the 96
held-out Polaris problems of the band. Training rows are split into all rolled-out teams and the teams trained on.
The diversity arm's approach count is the training judge's (Qwen3-4B); the average-success arm ran without a judge.
"""
import collections, json, os, re, statistics as S, sys

L = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/models/s3math_rl/logs")
RUNS = [("s3m_acc_os_s1", "Average success"), ("s3m_poly_os_s1", "Diversity")]
m = lambda xs: S.mean(xs) if xs else float("nan")
f = lambda x, n=2: "–" if x != x else f"{x:.{n}f}"


def rows(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


def timing(run):
    out = {}
    for mm in re.finditer(r"step:(\d+) - (.*)", open(f"{L}/{run}/train.log", errors="ignore").read()):
        d = dict(re.findall(r"([\w/\-]+):(?:np\.\w+\()?(-?[\d.]+(?:[eE][-+]?\d+)?)", mm.group(2)))
        if "timing_s/step" in d: out[int(mm.group(1))] = {k.split("/")[-1]: float(v) for k, v in d.items() if k.startswith("timing_s/")}
    return out


for run, arm in RUNS:
    if not os.path.exists(f"{L}/{run}/train.log"): continue
    judged = "poly" in run
    tm = timing(run); steps = sorted(tm)
    print(f"\n## {arm} arm (`{run}`): {len(steps)} training steps\n")
    if steps:
        k = ("gen", "old_log_prob", "update_actor", "update_weights", "step")
        print("Seconds per step (mean): " + ", ".join(f"{x} {m([tm[s][x] for s in steps if x in tm[s]]):.0f}" for x in k))
    # evaluation
    val = collections.defaultdict(list)
    for d in rows(f"{L}/{run}/teams/val_teams.jsonl"): val[(d.get("data_source", "math_500"), d["step"])].append(d)
    for src, name in (("polaris_heldout", "held-out Polaris, band (96)"), ("math_500", "MATH-500 (100)")):
        print(f"\nEvaluation on {name}:\n\n| step | teams | team any-correct | agent accuracy | tokens/agent | ended in allowance |" + (" distinct approaches among correct |" if judged else ""))
        print("|---|---|---|---|---|---|" + ("---|" if judged else ""))
        for (s_, st), g in sorted(val.items(), key=lambda kv: kv[0][1]):
            if s_ != src: continue
            print(f"| {st} | {len(g)} | {f(m([x['any_correct'] for x in g]), 3)} | {f(m([x['acc'] for x in g]), 3)} | {m([x['gen_tokens'] for x in g]):.0f} | {f(m([x['stop'] for x in g]))} |"
                  + (f" {f(m([x['clusters_correct'] for x in g]))} |" if judged else ""))
    # training, in windows of 20 steps
    kept = {}
    os_rows = rows(f"{L}/{run}/teams/oversample.jsonl")
    for d in os_rows:
        for u in d["kept"]: kept[u] = d["step"]
    tr = collections.defaultdict(list)
    for d in rows(f"{L}/{run}/teams/train_teams.jsonl"): tr[d["step"] // 20].append(d)
    print("\nTraining batches (band problems), per 20 steps; 'trained on' = the 8 problems kept each step:\n")
    print("| steps | rolled-out teams: any-correct | agent accuracy | trained-on teams: any-correct | agent accuracy | reward | tokens/agent | ended in allowance |" + (" distinct among correct |" if judged else ""))
    print("|---|---|---|---|---|---|---|---|" + ("---|" if judged else ""))
    for w, g in sorted(tr.items()):
        k = [x for x in g if x.get("problem_uid") in kept]
        print(f"| {w * 20}–{w * 20 + 19} | {f(m([x['any_correct'] for x in g]))} | {f(m([x['acc'] for x in g]))} | {f(m([x['any_correct'] for x in k]))} | {f(m([x['acc'] for x in k]))} | {f(m([x['team_reward'] for x in k]), 3)} "
              f"| {m([x['gen_tokens'] for x in k]) if k else float('nan'):.0f} | {f(m([x['stop'] for x in k]))} |" + (f" {f(m([x['clusters_correct'] for x in k]))} |" if judged else ""))
    # oversampling
    if os_rows:
        print("\nOversampling, per 20 steps:\n\n| steps | problems rolled out per step | dropped: all teams fail | dropped: all teams succeed | steps needing a second wave | rollout wait (s) |\n|---|---|---|---|---|---|")
        ow = collections.defaultdict(list)
        for d in os_rows: ow[(d["step"] - 1) // 20].append(d)
        for w, g in sorted(ow.items()):
            n = sum(x["rolled"] for x in g)
            print(f"| {w * 20}–{w * 20 + 19} | {n / len(g):.1f} | {sum(x['dropped_low'] for x in g) / n:.1%} | {sum(x['dropped_high'] for x in g) / n:.1%} | {sum(x['waves'] > 1 for x in g)} | {m([x['wait_s'] for x in g]):.0f} |")
        n = sum(x["rolled"] for x in os_rows)
        print(f"\nAll steps: {n} problems rolled out, {sum(x['dropped_low'] for x in os_rows) / n:.1%} dropped as all-fail, {sum(x['dropped_high'] for x in os_rows) / n:.1%} as all-succeed.")


# ---- side by side: the two arms at the same steps, same evaluation problems --------------------------------------------
# Approach count of the average-success arm: the training judge run afterwards on its saved evaluation transcripts
# (runs/judge_acc.sh -> runs/rl_div/acc_os_val.jsonl, same rubric and input as in training). Diversity arm: the count logged in training.
HERE = os.path.dirname(os.path.abspath(__file__))
off = {(d["step"], d["uid"]): len({c for c, k in zip(d["clusters"], d["correct"]) if k and c != 100})
       for d in rows(os.path.join(HERE, "runs", "rl_div", "acc_os_val.jsonl")) if not d["judge_fail"]}
import glob, hashlib
V = {}
for run, arm in RUNS:
    pid = {}                                             # (step, uid) -> problem; uids are new at every evaluation, the problem text is in the transcript
    for fn in glob.glob(f"{L}/{run}/teams/samples/val_step*.json"):
        t = json.load(open(fn)); pid[(t["step"], t["uid"])] = hashlib.md5(t["problem"].encode()).hexdigest()[:12]
    for d in rows(f"{L}/{run}/teams/val_teams.jsonl"):
        cc = d["clusters_correct"] if "poly" in run else off.get((d["step"], d["uid"]), float("nan"))
        V.setdefault((run, d.get("data_source", "math_500"), d["step"]), []).append(
            {"any": d["any_correct"], "acc": d["acc"], "tok": d["gen_tokens"], "n": round(4 * d["acc"]), "cc": cc, "pid": pid.get((d["step"], d["uid"]), d["uid"])})
A, P = RUNS[0][0], RUNS[1][0]
ok = lambda xs: [x for x in xs if x == x]
for src, name in (("polaris_heldout", "held-out Polaris, band (96 problems, 1 team each)"), ("math_500", "MATH-500 (100 problems, 1 team each)")):
    common = sorted(s for (r, s_, s) in V if r == A and s_ == src and (P, src, s) in V)
    if not common: continue
    print(f"\n## Side by side on {name}\n")
    print("Each cell: average-success arm / diversity arm. The approach count of a team is the number of distinct approaches among its correct "
          "solutions, so a team with no correct agent counts 0 and the all-teams mean is below 1 whenever many teams fail.\n")
    print("| step | team any-correct | agent accuracy | correct agents per team | distinct correct approaches, all teams (0 if none correct) "
          "| same, teams with 1+ correct | same, teams with 2+ correct | teams with 2+ distinct correct approaches | tokens/agent |")
    print("|---|---|---|---|---|---|---|---|---|")
    for s in common:
        a, p = V[(A, src, s)], V[(P, src, s)]
        def c(k, n=2, cond=0, fn=None):
            g = lambda t: f(m(ok([(fn(x) if fn else x[k]) for x in t if x["n"] >= cond and x["cc"] == x["cc"] or (k != "cc" and not fn and x["n"] >= cond)])), n)
            return f"{g(a)} / {g(p)}"
        print(f"| {s} | {c('any', 3)} | {c('acc', 3)} | {c('n')} | {c('cc')} | {c('cc', cond=1)} | {c('cc', cond=2)} | {c('cc', fn=lambda x: float(x['cc'] >= 2))} "
              f"| {m([x['tok'] for x in a]):.0f} / {m([x['tok'] for x in p]):.0f} |")
    # paired by problem, pooled over the later evaluations both arms reached (one evaluation of ~100 teams is noisy)
    late = [s for s in common if s >= 30]
    if late:
        print(f"\nSteps {late[0]}–{late[-1]} pooled ({len(late)} evaluations per arm), difference diversity − average-success, paired by problem "
              "(± = standard error over problems; one training seed per arm, so this is noise of the evaluation only):\n")
        for k, lab in (("any", "team any-correct"), ("acc", "agent accuracy"), ("cc", "distinct correct approaches, all teams"), ("cc2", "teams with 2+ distinct correct approaches"), ("tok", "tokens/agent")):
            per = {}
            for run in (A, P):
                for s in late:
                    if k.startswith("cc") and not ok([x["cc"] for x in V[(A, src, s)]]): continue      # step not judged yet for the average-success arm
                    for x in V[(run, src, s)]:
                        v_ = float(x["cc"] >= 2) if k == "cc2" and x["cc"] == x["cc"] else x.get(k, float("nan"))
                        if v_ == v_: per.setdefault(x["pid"], {}).setdefault(run, []).append(v_)
            d = [m(v[P]) - m(v[A]) for v in per.values() if A in v and P in v]
            if len(d) < 2: continue
            a, p = m([m(v[A]) for v in per.values() if A in v and P in v]), m([m(v[P]) for v in per.values() if A in v and P in v])
            n = 0 if k == "tok" else 3
            print(f"- {lab}: average-success {a:.{n}f}, diversity {p:.{n}f}, difference {m(d):+.{n}f} ± {S.stdev(d) / len(d) ** 0.5:.{n}f} ({len(d)} problems)")
