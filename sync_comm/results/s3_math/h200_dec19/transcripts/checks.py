"""Cross-checks for the report, no model involved except the saved reads: (1) reader vs training judge on the same teams, paired;
(2) agents whose wrong final answer was already on the board in a teammate's REPORT, over all 4,800 teams per checkpoint;
(3) how many hard Polaris problems neither run has seen. Usage: python checks.py"""
import collections, json, os, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.expanduser("~/models/s3math_rl/h200_dec19")
TAGS = [("h_sft", "SFT start"), ("h_poly100", "diversity 100"), ("h_poly200", "diversity 200"), ("h_any100", "MARL 100"), ("h_any200", "MARL 200")]
R = collections.defaultdict(dict)
for l in open(f"{HERE}/reads.jsonl"):
    r = json.loads(l); R[r["tag"]][r["id"]] = r
ids = sorted(set.intersection(*(set(R[t]) for t, _ in TAGS)))
J = {}
for t, _ in TAGS:
    for l in open(f"{D}/passk/{t}/polaris_test.clusters.jsonl"):
        c = json.loads(l)
        if c["team"] == 0 and not c.get("judge_fail"): J[(t, c["id"])] = c["clusters"]
def pm(v): v = np.asarray(v, float); return f"{v.mean():+.2f} (se {v.std(ddof=1) / np.sqrt(len(v)):.2f})"
print(f"(1) reader vs judge, {len(ids)} problems, team 0")
for t, n in TAGS:
    rd = np.array([R[t][i]["distinct_methods_executed"] for i in ids]); jd = np.array([len({c for c in J[(t, i)] if c != 100}) if (t, i) in J else np.nan for i in ids]); ok = ~np.isnan(jd)
    rc = [R[t][i]["distinct_correct_methods"] for i in ids if max(R[t][i]["correct"])]; jc = [len({c for c, s in zip(J[(t, i)], R[t][i]["correct"]) if s and c != 100}) for i in ids if max(R[t][i]["correct"]) and (t, i) in J]
    r2 = np.mean([R[t][i]["distinct_correct_methods"] >= 2 for i in ids]); j2 = np.mean([len({c for c, s in zip(J[(t, i)], R[t][i]["correct"]) if s and c != 100}) >= 2 for i in ids if (t, i) in J])
    print(f"  {n:14s} reader {rd.mean():.2f}  judge {np.nanmean(jd):.2f}  corr {np.corrcoef(rd[ok], jd[ok])[0, 1]:+.2f} | among correct agents: reader {np.mean(rc):.2f} judge {np.mean(jc):.2f} | teams with 2+ correct methods: reader {r2:.2f} judge {j2:.2f}")
for a, b in (("h_poly200", "h_sft"), ("h_poly200", "h_poly100"), ("h_poly200", "h_any200"), ("h_poly100", "h_any100"), ("h_any200", "h_sft")):
    print(f"  reader methods {a} - {b}: {pm([R[a][i]['distinct_methods_executed'] - R[b][i]['distinct_methods_executed'] for i in ids])}; "
          f"judge: {pm([len({c for c in J[(a, i)] if c != 100}) - len({c for c in J[(b, i)] if c != 100}) for i in ids if (a, i) in J and (b, i) in J])}")

print("(2) answers already on the board, all teams")
for t, n in TAGS:
    s = collections.defaultdict(list)
    for l in open(f"{D}/passk/{t}/polaris_test.jsonl"):
        r = json.loads(l); reps = [(m["t"], m["from"], re.sub(r".*answer:\s*", "", m["text"], flags=re.S).strip()) for m in r["log"] if m["text"].startswith("REPORT")]
        first = min(reps, default=None)
        for a in r["agents"]:
            ans = str(a["answer"]).strip() if a["answer"] not in (None, "") else None
            mine = min((x[0] for x in reps if x[1] == a["agent_id"]), default=10 ** 9)          # an agent that reports before anyone else is not following
            seen = {x[2] for x in reps if x[1] != a["agent_id"] and x[0] < mine}
            s["follows"].append(ans is not None and ans in seen)
            if ans is not None and not a["correct"]: s["wrong_follows"].append(ans in seen)
            if ans is not None and a["correct"]: s["right_follows"].append(ans in seen)
        if first:
            fa = next(a for a in r["agents"] if a["agent_id"] == first[1]); s["first_tokens"].append(fa["gen_tokens"]); s["first_correct"].append(fa["correct"])
            others = [a for a in r["agents"] if a["agent_id"] != first[1]]
            s["others_match_first"].append(np.mean([str(a["answer"]).strip() == first[2] for a in others]))
            s["others_match_first_wrong" if not fa["correct"] else "others_match_first_right"].append(np.mean([str(a["answer"]).strip() == first[2] for a in others]))
    print(f"  {n:14s} " + "  ".join(f"{k} {np.mean(v):.3f}" if np.mean(v) < 10 else f"{k} {np.mean(v):.0f}" for k, v in s.items()))

print("(3) hard Polaris problems not yet used")
ix = json.load(open(os.path.join(HERE, "../../../../s3_math/data/rl/train_difficulty_index.json")))
held = set(ix["heldout_counts"]); cnt = {str(p[1]): p[2] for p in ix["problems"]}
seen = set()
for run in ("s3m_poly_h1", "s3m_any_h1"):
    for l in open(f"{D}/{run}/teams/train_teams.jsonl"):
        x = json.loads(l); seen.add(str(x.get("id", x.get("uid"))).split("/")[-1])
print("  evaluated", len(cnt), "| held-out", len(held), "| ids seen in the two runs", len(seen), list(seen)[:3], list(cnt)[:3], list(held)[:3])
for c in range(5): print(f"  base count {c}: {sum(1 for k, v in cnt.items() if v == c)} evaluated, {sum(1 for k, v in cnt.items() if v == c and k not in seen and k not in held)} neither rolled out nor in the held-out 300")

print("(4) team success vs what four independent agents of the same per-problem accuracy would get (all 4,800 teams)")
for t, n in TAGS:
    pp = json.load(open(f"{D}/passk/{t}/polaris_test_passk.json"))["per_problem"]
    a = np.array([v["agents_ok"] / 64 for v in pp.values()]); team = np.array([v["teams_ok"] / 16 for v in pp.values()])
    print(f"  {n:14s} agent accuracy {a.mean():.3f}  team success {team.mean():.3f}  four independent agents {np.mean(1 - (1 - a) ** 4):.3f}  shortfall {np.mean(1 - (1 - a) ** 4) - team.mean():+.3f}")

print("(5) second DeepSeek pass (audit_full.py: the Dec 7 audit's question, full text), problems read for all five checkpoints")
A = collections.defaultdict(dict)
if os.path.exists(f"{HERE}/audit_full.jsonl"):
    for l in open(f"{HERE}/audit_full.jsonl"):
        r = json.loads(l); A[r["tag"]][r["id"]] = r
    both = sorted(set.intersection(*(set(A[t]) for t, _ in TAGS)) & set(ids)); print("  problems:", len(both))
    for t, n in TAGS:
        a = [A[t][i]["distinct_methods"] for i in both]; ac = [A[t][i]["distinct_correct_methods"] for i in both if max(A[t][i]["correct"])]
        f = [R[t][i]["distinct_methods_executed"] for i in both]; jd = [len({c for c in J[(t, i)] if c != 100}) for i in both if (t, i) in J]
        print(f"  {n:14s} second pass {np.mean(a):.2f}  among correct {np.mean(ac):.2f}  | first pass {np.mean(f):.2f}  judge {np.mean(jd):.2f}  | corr second/first {np.corrcoef(a, f)[0, 1]:+.2f}  "
              f"second/judge {np.corrcoef(a[:len(jd)], jd)[0, 1] if len(jd) == len(a) else float('nan'):+.2f}  claimed-but-same {np.mean([bool(A[t][i].get('claimed_but_same')) for i in both]):.2f}  degenerate {np.mean([A[t][i].get('degenerate', 0) for i in both]):.2f}")
    for a, b in (("h_poly200", "h_sft"), ("h_poly200", "h_poly100"), ("h_poly200", "h_any200"), ("h_poly100", "h_any100"), ("h_any200", "h_sft")):
        print(f"  second pass {a} - {b}: {pm([A[a][i]['distinct_methods'] - A[b][i]['distinct_methods'] for i in both])}")
    for a, b in (("h_poly200", "h_any200"), ("h_poly200", "h_sft"), ("h_poly100", "h_any100")):      # 0 for a team with no correct agent, so the pairs stay complete
        print(f"  methods among correct agents, {a} - {b}: second pass {pm([A[a][i]['distinct_correct_methods'] - A[b][i]['distinct_correct_methods'] for i in both])}; "
              f"first pass {pm([R[a][i]['distinct_correct_methods'] - R[b][i]['distinct_correct_methods'] for i in ids])}; "
              f"judge {pm([len({c for c, s in zip(J[(a, i)], R[a][i]['correct']) if s and c != 100}) - len({c for c, s in zip(J[(b, i)], R[b][i]['correct']) if s and c != 100}) for i in ids if (a, i) in J and (b, i) in J])}")
    print("  teams with 2+ correct methods, second pass:", "; ".join(f"{n} {np.mean([A[t][i]['distinct_correct_methods'] >= 2 for i in both]):.2f}" for t, n in TAGS))
    print("  teams read per checkpoint, second pass:", {n: len(A[t]) for t, n in TAGS})
