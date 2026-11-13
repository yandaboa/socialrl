"""Convert an s3 eval pickle (gen_s3.py) into per-team sample JSONs in the format written by the training run
(teams/samples/*.json), so audit_messages.py and make_sample_generations.py work on eval transcripts.
Usage: python eval_to_samples.py PKL OUT_DIR [N_TEAMS=150] [SEED=0]   (needs PKL's .scores.json and .clusters.json next to it)"""
import json, os, pickle, random, sys
f, out = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 150; seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
d = pickle.load(open(f, "rb")); b = f[:-4]
sc = {x["idx"]: x for x in json.load(open(b + ".scores.json"))}; cl = json.load(open(b + ".clusters.json"))
teams = [(r, t) for r in d for t in range(r["teams"])]
random.Random(seed).shuffle(teams); os.makedirs(out, exist_ok=True)
for k, (r, t) in enumerate(teams[:N]):
    n = r["n"]; cc = sc[r["idx"]]["correct"][t * n:(t + 1) * n]; kk = cl[str(r["idx"])][str(t)]; ags = r["s3"][t * n:(t + 1) * n]; texts = r["texts"][t * n:(t + 1) * n]
    agents = []
    for a, c, k_, tx in zip(ags, cc, kk, texts):
        ev = [dict(e, type="read") if e["type"] == "opening_read" else e for e in a["events"]]
        agents.append({"agent_id": a["name"], "text": tx, "answer": a["answer"], "finish": a["finish"], "correct": int(c), "cluster": k_, "adv": 0.0, "events": ev, "transcript": a["transcript"],
                       "n_send": a["stats"]["n_msg"], "n_recv": a["stats"]["n_read"], "n_push": a["stats"]["n_notif"]})
    u = len({x for x in kk if x != 100}); acc = sum(cc) / n; uid = f"{r['idx']:04d}eval-t{t}"
    rec = {"problem": r["problem"], "gt": r["gt"], "step": 0, "uid": uid, "problem_uid": f"{r['idx']:04d}eval", "team_idx": t, "teams_per_problem": r["teams"], "acc": acc, "clusters": u, "set_score": acc * u / n,
           "team_adv": 0.0, "sends": sum(a["n_send"] for a in agents) / n, "recv": sum(a["n_recv"] for a in agents) / n, "gen_tokens": sum(a["used"] + a["final_used"] for a in ags) / n, "cond": r["cond"],
           "log": r["s3_log"][t], "agents": agents}
    json.dump(rec, open(os.path.join(out, f"train_step0_{uid}.json"), "w"), ensure_ascii=False)
print("wrote", min(N, len(teams)), "teams to", out)
