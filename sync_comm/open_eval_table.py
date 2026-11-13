"""Results table for run_open_eval.sh. Usage: python open_eval_table.py TAG [TAG ...]  (reads out/TAG__math_500__COND_pN.{pkl,scores.json,clusters.json})"""
import glob, json, os, pickle, re, sys
rows = []
for tag in sys.argv[1:]:
    for f in sorted(glob.glob(f"out/{tag}__math_500__*.pkl")):
        b = f[:-4]
        if not (os.path.exists(b + ".scores.json") and os.path.exists(b + ".clusters.json")):
            continue
        d = pickle.load(open(f, "rb")); sc = {x["idx"]: x for x in json.load(open(b + ".scores.json"))}; cl = json.load(open(b + ".clusters.json"))
        A = dict(acc=[], pas=[], clus=[], sets=[], msg=[], direct=[], opened=[], after=[], rd=[], tok=[], silent=[], first_t=[])
        for r in d:
            n = r["n"]; c = sc[r["idx"]]["correct"]
            for t in range(r["teams"]):
                cc = c[t * n:(t + 1) * n]; kk = cl[str(r["idx"])][str(t)]; ags = r["s3"][t * n:(t + 1) * n]
                sends = [e for a in ags for e in a["events"] if e["type"] == "send"]
                a_ = sum(cc) / n; u = len({x for x in kk if x != 100})
                A["acc"].append(a_); A["pas"].append(any(cc)); A["clus"].append(u); A["sets"].append(a_ * u / n)
                A["msg"].append(len(sends) / n); A["direct"].append(sum(e["to"] != "all" for e in sends) / n)
                A["opened"].append(sum(any(e.get("opening") for e in a["events"] if e["type"] == "send") for a in ags) / n)
                A["after"].append(sum(not e.get("opening") for e in sends) / n)
                A["rd"].append(sum(a["stats"]["n_read"] for a in ags) / n); A["tok"].append(sum(a["used"] + a["final_used"] for a in ags) / n); A["silent"].append(not sends)
                A["first_t"] += [min(e["t"] for e in a["events"] if e["type"] == "send") for a in ags if any(e["type"] == "send" for e in a["events"])]
        m = lambda x: sum(x) / max(len(x), 1)
        rows.append(dict(model=tag, cond=re.search(r"math_500__(.*)$", b)[1], teams=len(A["acc"]), acc=m(A["acc"]), pass4=m(A["pas"]), clusters=m(A["clus"]), set_score=m(A["sets"]), msgs=m(A["msg"]),
                         opening_rate=m(A["opened"]), msgs_after_opening=m(A["after"]), direct_msgs=m(A["direct"]), reads=m(A["rd"]), tokens=m(A["tok"]), silent_teams=m(A["silent"]),
                         first_send_median=(sorted(A["first_t"])[len(A["first_t"]) // 2] if A["first_t"] else None)))
for r in rows:
    print("%-11s %-16s teams %4d acc %.3f pass@4 %.3f clusters %.2f set %.3f | msgs/agent %.2f (opening %.2f, later %.2f, direct %.2f) reads %.2f first-send@%s tok %.0f silent %.2f" % (
        r["model"], r["cond"], r["teams"], r["acc"], r["pass4"], r["clusters"], r["set_score"], r["msgs"], r["opening_rate"], r["msgs_after_opening"], r["direct_msgs"], r["reads"], r["first_send_median"], r["tokens"], r["silent_teams"]))
json.dump(rows, open("out/open_eval_table_%s.json" % "_".join(sys.argv[1:]), "w"), indent=1)
