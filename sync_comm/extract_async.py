"""Pick illustrative async teams and dump them (events, per-agent transcripts, correctness, judge clusters) for the web page.
Usage: python extract_async.py OUT_JSON PKL [PKL ...]   (run on the node; .scores.json / .clusters.json next to each pkl)"""
import json, os, pickle, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_sync import boxed

N = 8
out = {"teams": [], "stats": {}}
for pkl in sys.argv[2:]:
    data = pickle.load(open(pkl, "rb"))
    sc = {x["idx"]: x for x in json.load(open(pkl.replace(".pkl", ".scores.json")))} if os.path.exists(pkl.replace(".pkl", ".scores.json")) else {}
    cf = pkl.replace(".pkl", ".clusters.json")
    cl = json.load(open(cf)) if os.path.exists(cf) else {}
    tag = os.path.basename(pkl).replace(".pkl", "")
    cands = []
    for r in data:
        for t in range(r["teams"]):
            sl = slice(t * N, (t + 1) * N)
            ags = r["async"][sl]
            correct = sc[r["idx"]]["correct"][sl] if sc else [0] * N
            clusters = cl.get(str(r["idx"]), {}).get(str(t))
            sends = [e for a in ags for e in a["events"] if e["type"] == "send" and e.get("text")]
            targeted = sum(1 for e in sends if e["to"] is not None)
            waits = sum(a["n_wait"] for a in ags)
            uniq = len(set(c for c in clusters if c != 100)) if clusters else None
            cands.append({"tag": tag, "set": r["set"], "idx": r["idx"], "team": t, "problem": r["problem"], "gt": r["gt"], "correct": correct, "clusters": clusters, "uniq": uniq,
                          "n_msgs": len(sends), "targeted": targeted, "waits": waits, "acc": sum(correct) / N, "answers": [boxed(s) for s in r["texts"][sl]],
                          "agents": [{"events": a["events"], "transcript": a["transcript"], "n_send": a["n_send"], "n_recv": a["n_recv"], "n_push": a["n_push"], "n_wait": a["n_wait"], "finish": f, "len": l}
                                     for a, f, l in zip(ags, r["finish"][sl], r["lens"][sl])]})
    out["stats"][tag] = {"teams": len(cands), "msgs_per_team": sum(c["n_msgs"] for c in cands) / len(cands), "targeted_frac": sum(c["targeted"] for c in cands) / max(1, sum(c["n_msgs"] for c in cands)),
                         "teams_with_targeted": sum(c["targeted"] > 0 for c in cands) / len(cands), "teams_with_wait": sum(c["waits"] > 0 for c in cands) / len(cands),
                         "silent_teams": sum(c["n_msgs"] == 0 for c in cands) / len(cands)}
    # picks: most diverse-and-correct, a targeted-message team, a chatty team, a silent-ish team, a team where accuracy is mixed (someone corrected?)
    def pick(key, cond=lambda c: True):
        xs = [c for c in cands if cond(c) and c["idx"] not in used]
        if not xs:
            return None
        c = max(xs, key=key)
        used.add(c["idx"])
        return c
    used = set()
    picks = [("most distinct correct approaches", pick(lambda c: ((c["uniq"] or 0) * c["acc"], c["n_msgs"]), lambda c: c["n_msgs"] >= 4)),
             ("directed messages (agent-to-agent)", pick(lambda c: (c["targeted"], c["acc"]), lambda c: c["targeted"] >= 2)),
             ("busiest exchange", pick(lambda c: c["n_msgs"])),
             ("mixed correctness, someone got corrected?", pick(lambda c: (-abs(c["acc"] - 0.5), c["n_msgs"]), lambda c: 0.25 <= c["acc"] <= 0.75 and c["n_msgs"] >= 3)),
             ("uses wait_for_messages", pick(lambda c: (c["waits"], c["n_msgs"]), lambda c: c["waits"] >= 2)),
             ("nobody talked", pick(lambda c: -c["n_msgs"], lambda c: c["n_msgs"] == 0))]
    for why, c in picks:
        if c:
            out["teams"].append({"why": why, **c})
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print("wrote", sys.argv[1], len(out["teams"]), "teams", json.dumps(out["stats"], indent=1))
