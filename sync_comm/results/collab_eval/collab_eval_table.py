"""Table for the free-form-protocol prompt eval (teams of 4, MATH-500). Usage: python collab_eval_table.py [TAG ...]"""
import json, os, pickle, sys
def summarize(tag, cond, n=4):
    b = f"out/{tag}__math_500__{cond}_n4"
    d = pickle.load(open(b + ".pkl", "rb")); sc = {x["idx"]: x for x in json.load(open(b + ".scores.json"))}; cl = json.load(open(b + ".clusters.json"))
    accs, clus, sets, pas, msg, rd, tok, nomsg, teams, mx = [], [], [], [], [], [], [], 0, 0, []
    for r in d:
        c = sc[r["idx"]]["correct"]
        for t in range(r["teams"]):
            cc = c[t * n:(t + 1) * n]; kk = cl[str(r["idx"])][str(t)]; ags = r["s3"][t * n:(t + 1) * n]
            teams += 1; a = sum(cc) / n; accs.append(a); pas.append(any(cc)); u = len({x for x in kk if x != 100}); clus.append(u); sets.append(a * u / n)
            msg.append(sum(x["stats"]["n_msg"] for x in ags) / n); rd.append(sum(x["stats"]["n_read"] for x in ags) / n); tok.append(sum(x["used"] + x["final_used"] for x in ags) / n); nomsg += not r["s3_log"][t]
    m = lambda x: sum(x) / max(len(x), 1)
    return dict(model=tag, cond=cond, teams=teams, acc=m(accs), pass4=m(pas), clusters=m(clus), set_score=m(sets), msgs=m(msg), reads=m(rd), tokens=m(tok), silent_teams=nomsg / teams)
rows = []
for tag in (sys.argv[1:] or ["q35_4b_base", "q35_4b_post"]):
    for cond in ("s3_nocomm", "s3_coord_min", "s3_goal"):
        if os.path.exists(f"out/{tag}__math_500__{cond}_n4.clusters.json"):
            rows.append(summarize(tag, cond))
for r in rows:
    print("%-12s %-13s teams %d acc %.3f pass@4 %.3f clusters %.2f set %.3f msgs/agent %.2f read-calls/agent %.2f tok/agent %.0f silent teams %.2f" % (r["model"], r["cond"], r["teams"], r["acc"], r["pass4"], r["clusters"], r["set_score"], r["msgs"], r["reads"], r["tokens"], r["silent_teams"]))
json.dump(rows, open("out/collab_eval_table.json", "w"), indent=1)
