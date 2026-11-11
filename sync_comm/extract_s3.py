"""Pick illustrative s3 teams for the web page. Usage: python extract_s3.py OUT_JSON PKL [PKL ...]  (scores/clusters json next to each pkl)"""
import json, os, pickle, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_sync import boxed

out = {"teams": [], "stats": {}}
for pkl in sys.argv[2:]:
    data = pickle.load(open(pkl, "rb"))
    sc = {x["idx"]: x for x in json.load(open(pkl.replace(".pkl", ".scores.json")))} if os.path.exists(pkl.replace(".pkl", ".scores.json")) else {}
    cf = pkl.replace(".pkl", ".clusters.json"); cl = json.load(open(cf)) if os.path.exists(cf) else {}
    tag = os.path.basename(pkl).replace(".pkl", "")
    cands = []
    for r in data:
        n = r.get("n", 8)
        for t in range(r["teams"]):
            ags = r["s3"][t * n:(t + 1) * n]; log = r["s3_log"][t]
            correct = sc[r["idx"]]["correct"][t * n:(t + 1) * n] if sc else [0] * n
            clusters = cl.get(str(r["idx"]), {}).get(str(t))
            uniq = len(set(c for c in clusters if c != 100)) if clusters else None
            direct = sum(1 for m in log if m["to"] != "all")
            reads = sum(a["stats"]["n_read"] for a in ags); idles = sum(a["stats"]["n_idle"] for a in ags)
            cands.append({"tag": tag, "set": r["set"], "idx": r["idx"], "team": t, "n": n, "problem": r["problem"], "gt": r["gt"], "correct": correct, "clusters": clusters, "uniq": uniq,
                          "n_msgs": len(log), "direct": direct, "reads": reads, "idles": idles, "acc": sum(correct) / n, "answers": [a["answer"] for a in ags], "log": log,
                          "agents": [{"name": a["name"], "events": a["events"], "transcript": a["transcript"], "stats": a["stats"], "finish": a["finish"], "used": a["used"], "final_used": a["final_used"]} for a in ags]})
    out["stats"][tag] = {"teams": len(cands), "msgs_per_team": sum(c["n_msgs"] for c in cands) / len(cands), "direct_frac": sum(c["direct"] for c in cands) / max(1, sum(c["n_msgs"] for c in cands)),
                         "reads_per_team": sum(c["reads"] for c in cands) / len(cands), "silent_teams": sum(c["n_msgs"] == 0 for c in cands) / len(cands)}
    used = set()

    def pick(key, cond=lambda c: True):
        xs = [c for c in cands if cond(c) and c["idx"] not in used]
        if not xs:
            return None
        c = max(xs, key=key); used.add(c["idx"]); return c
    picks = [("most distinct correct approaches", pick(lambda c: ((c["uniq"] or 0) * c["acc"], c["n_msgs"]), lambda c: c["n_msgs"] >= 3)),
             ("messages actually read", pick(lambda c: (c["reads"], c["n_msgs"]), lambda c: c["reads"] >= 3)),
             ("direct (named) messages", pick(lambda c: (c["direct"], c["acc"]), lambda c: c["direct"] >= 2)),
             ("busiest exchange", pick(lambda c: c["n_msgs"])),
             ("agents went idle and were woken", pick(lambda c: (c["idles"], c["n_msgs"]), lambda c: c["idles"] >= 2)),
             ("mixed correctness", pick(lambda c: (-abs(c["acc"] - 0.5), c["n_msgs"]), lambda c: 0.25 <= c["acc"] <= 0.75 and c["n_msgs"] >= 2)),
             ("nobody messaged", pick(lambda c: -c["n_msgs"], lambda c: c["n_msgs"] == 0))]
    for why, c in picks:
        if c:
            out["teams"].append({"why": why, **c})
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print("wrote", sys.argv[1], len(out["teams"]), "teams", json.dumps(out["stats"], indent=1))
