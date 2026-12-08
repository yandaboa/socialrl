"""Pack recorded evaluation episodes and their trees into data files for the replay page (viz/site/index.html).

    ~/.venvs/s3explore/bin/python viz/build_viz_data.py [--trees 8] [--seeds 2]

Nothing is re-run: every episode is the stored record of a held-out evaluation (results/s3_rl, s3_rl_B, s3_fair). The same trees
(the first --trees of the 32 evaluation trees) and the same evaluation seeds are taken for every model, never chosen by outcome.
Writes viz/site/data/<condition>.json (one tree / one episode per line) and viz/site/data/index.json."""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import tree_env as te  # noqa: E402

R = os.path.join(HERE, "../../results")
RA, RB, RF = (os.path.join(R, x) for x in ("s3_rl", "s3_rl_B", "s3_fair"))
LV = {"add": 2, "mod": 4, "mul": 4}

# model = (key, label, group, results dir, evaluation label)
A_ALL = [("sft", "SFT start", "Before RL", RA, "sft_A"),
         ("team1", "Normal MARL", "seed 1", RA, "A_team_s1"), ("poly1", "Polychromic", "seed 1", RA, "A_poly_s1"), ("div1", "Diverse", "seed 1", RA, "A_div_s1"),
         ("team2", "Normal MARL", "seed 2", RA, "A_team_s2"), ("poly2", "Polychromic", "seed 2", RA, "A_poly_s2"), ("div2", "Diverse", "seed 2", RA, "A_div_s2")]
A_6 = [("sft", "SFT start", "Before RL", RA, "sft_A"),
       ("team1", "Normal MARL", "seed 1", RA, "A6_team_s1"), ("poly1", "Polychromic (dead-end count)", "seed 1", RB, "A6_poly_s1"), ("div1", "Diverse", "seed 1", RA, "A6_div_s1"),
       ("polyS1", "Polychromic (exit count)", "seed 1", RF, "A6s_poly_s1"), ("polyS2", "Polychromic (exit count)", "seed 2", RF, "A6s_poly_s2"), ("div2", "Diverse", "seed 2", RF, "A6_div_s2")]
B_AM = [("sft", "SFT start", "Before RL", RB, "sft_B"),
        ("team1", "Normal MARL", "seed 1", RB, "B_team_s1"), ("poly1", "Polychromic (dead-end count)", "seed 1", RB, "B_poly_s1"), ("div1", "Diverse (family count)", "seed 1", RB, "B_div_s1")]
B_FAIR = [("sft", "SFT start (rebuilt)", "Before RL", RF, "sft_B"),
          ("poly1", "Polychromic (family count)", "seed 1", RF, "B2_poly_s1"), ("div1", "Diverse (family count)", "seed 1", RF, "B2_div_s1"),
          ("poly2", "Polychromic (family count)", "seed 2", RF, "B2_poly_s2"), ("div2", "Diverse (family count)", "seed 2", RF, "B2_div_s2")]

# condition = (id, setting, training, test label, evaluation name, Tree kwargs, allowance, models, note)
CONDS = [
    ("a-all-one-exit", "A", "Trained with every dead end an exit", "One exit (out of distribution)", "sparse_a4000", {"exits": 1}, 4000, A_ALL, "The episode stops when the first explorer reaches the exit."),
    ("a-all-train", "A", "Trained with every dead end an exit", "Every dead end an exit (training distribution)", "dense_a2500", {"exits": "all"}, 2500, A_ALL, "The episode stops when the first explorer reaches an exit."),
    ("a-6of9-one-exit", "A", "Trained with 6 of 9 dead ends exits", "One exit (out of distribution)", "sparse_a4000", {"exits": 1}, 4000, A_6, "The episode stops when the first explorer reaches the exit."),
    ("a-6of9-train", "A", "Trained with 6 of 9 dead ends exits", "6 of 9 dead ends exits (training distribution)", "dense6_a2500", {"exits": 6}, 2500, A_6, "The episode stops when the first explorer reaches an exit."),
    ("b-am-all-open", "B", "Morning runs (poly counts dead ends)", "All exits open (training distribution)", "id_a3000", {"exits": "all", "math": {"levels": LV}}, 3000, B_AM, "The episode stops when the first explorer reaches an exit."),
    ("b-am-easy-blocked", "B", "Morning runs (poly counts dead ends)", "No exit behind the easy family", "blocked_a3000", {"exits": "all", "math": {"levels": LV, "block": ["add"]}}, 3000, B_AM, "Dead ends behind addition/subtraction are real dead ends."),
    ("b-am-one-exit", "B", "Morning runs (poly counts dead ends)", "One exit", "sparse_a3000", {"exits": 1, "math": {"levels": LV}}, 3000, B_AM, "The episode stops when the first explorer reaches the exit."),
    ("b-fair-all-open", "B", "Rerun: both objectives count families", "All exits open (training distribution)", "id_a3000", {"exits": "all", "math": {"levels": LV}}, 3000, B_FAIR, "The episode stops when the first explorer reaches an exit."),
    ("b-fair-easy-blocked", "B", "Rerun: both objectives count families", "No exit behind the easy family", "blocked_a3000", {"exits": "all", "math": {"levels": LV, "block": ["add"]}}, 3000, B_FAIR, "Dead ends behind addition/subtraction are real dead ends."),
    ("b-fair-one-exit", "B", "Rerun: both objectives count families", "One exit", "sparse_a3000", {"exits": 1, "math": {"levels": LV}}, 3000, B_FAIR, "The episode stops when the first explorer reaches the exit."),
]


def tree_record(t):
    lab = list(t.doors.keys())                      # room labels in construction order (start first)
    return {"seed": t.seed, "start": t.start, "rooms": lab, "parent": [t.parent[r] for r in lab], "doors": {r: list(t.doors[r]) for r in lab},
            "leaves": list(t.leaves), "forks": list(t.forks), "exits": sorted(t.exits), "family": dict(t.family),
            "gates": {r: {"door": g["door"], "challenge": g["challenge"], "answer": g["answer"], "family": g["family"]} for r, g in t.gates.items()}}


def events(ep):
    """One time-ordered list: every assistant response of every explorer with what the environment did and returned."""
    out = []
    for ai, n in enumerate(ep["names"]):
        pv = ep["private"][n]
        logs = [e for e in ep["log"] if e["agent"] == n]
        wakes = [m["t"] for m in ep.get("mail") or [] if m.get("ev") == "notify" and m.get("to") == n]      # when each notification reached this explorer
        li, wi, last_t, sub = 0, 0, 0.0, 0
        for i, e in enumerate(pv):
            if e["role"] != "assistant":
                continue
            ret = pv[i + 1]["outputs"] if i + 1 < len(pv) and pv[i + 1]["role"] == "tool" else []
            ev = {"a": ai, "text": e.get("text", ""), "ntok": e.get("n_tok"), "ret": ret}
            if "call" in e and li < len(logs):      # the response reached the environment: its log entry carries the global order
                lg = logs[li]; li += 1
                ev.update(t=lg["t"], tool=lg["tool"], args=lg["args"], ok=lg["ok"], room=lg["room"])
                for k in ("to_room", "exit", "result", "read_ids"):
                    if k in lg:
                        ev[k] = lg[k]
                last_t, sub = float(lg["t"]), 0
            else:                                   # ended without a tool call (idle), was interrupted by a notification, or ran out of allowance:
                sub += 1                            # no global step of its own, so it is placed just after its own last action or the notification that woke it
                ev.update(t=round(last_t + 0.01 * sub, 2), tool=None, ok=None, room=None, closed=e.get("closed_by"))
            for o in ret:                           # a notification in what came back wakes the next response
                if '"unread_by_sender"' in o and wi < len(wakes):
                    if wakes[wi] > last_t:
                        last_t, sub = float(wakes[wi]), 0
                    wi += 1
            out.append(ev)
        assert li == len(logs), (ep["ep_seed"], n, li, len(logs))
    out.sort(key=lambda x: (x["t"], x["a"]))
    sends = {m["t"]: m["id"] for m in ep.get("mail") or [] if m.get("ev") == "send"}
    for ev in out:
        if ev["tool"] == "message" and ev["t"] in sends:
            ev["msg_id"] = sends[ev["t"]]
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--trees", type=int, default=8); ap.add_argument("--seeds", type=int, default=2); a = ap.parse_args()
    out_dir = os.path.join(HERE, "site/data"); os.makedirs(out_dir, exist_ok=True)
    index = []
    for cid, setting, training, test, name, kw, allowance, models, note in CONDS:
        have, eps, trees, system, seeds = [], [], {}, None, None
        for key, label, group, res, lab in models:
            p = os.path.join(res, "evals", lab, name, "episodes.jsonl")
            sp = os.path.join(res, "evals", lab, name, "summary.json")
            if not (os.path.exists(p) and os.path.exists(sp)):
                continue
            s = json.load(open(sp))["metrics"]["success"]
            n_kept = 0
            for line in open(p):
                ep = json.loads(line)
                if ep["tree_index"] >= a.trees:
                    continue
                seeds = seeds or sorted({json.loads(l)["eval_seed"] for l in open(p)})[:a.seeds]
                if ep["eval_seed"] not in seeds:
                    continue
                ti = ep["tree_index"]
                if ti not in trees:
                    t = te.Tree(ep["tree_seed"], d=ep["depth"], **kw)
                    trees[ti] = (t, tree_record(t))
                t = trees[ti][0]
                assert t.map_hash == ep["map_hash"], (cid, lab, ti, "tree does not match the recorded map hash")
                n0 = ep["names"][0]
                system = system or {"agent": n0, "system": ep["private"][n0][0]["content"]}
                eps.append({"model": key, "tree": ti, "seed": ep["eval_seed"], "names": ep["names"], "success": ep["success"], "winner": ep["winner"], "exited": ep["exited"],
                            "termination": ep["termination"], "first_user": ep["private"][n0][1]["content"],
                            "agents": [{k: ep["agents"][n].get(k) for k in ("state", "gen_tokens", "moves", "invalid", "solved", "wrong", "sealed")} for n in ep["names"]],
                            "events": events(ep)})
                n_kept += 1
            have.append({"key": key, "label": label, "group": group, "run": lab, "success": round(100 * s["mean"], 1), "se": round(100 * (s["se"] or 0), 1), "episodes": n_kept})
        if len(have) < 2:
            print(f"{cid}: skipped ({len(have)} models with data)"); continue
        meta = {"id": cid, "setting": setting, "training": training, "test": test, "allowance": allowance, "note": note, "models": have, "seeds": seeds, "trees": sorted(trees), "prompt": system}
        path = os.path.join(out_dir, cid + ".json")
        with open(path, "w") as f:
            f.write('{"meta": ' + json.dumps(meta) + ',\n"trees": [\n' + ",\n".join(json.dumps({"index": ti, **trees[ti][1]}) for ti in sorted(trees)) + '\n],\n"episodes": [\n' + ",\n".join(json.dumps(e) for e in eps) + "\n]}\n")
        index.append({k: meta[k] for k in ("id", "setting", "training", "test", "allowance", "note", "models", "seeds", "trees")} | {"bytes": os.path.getsize(path)})
        print(f"{cid}: {len(have)} models, {len(trees)} trees, {len(eps)} episodes, {os.path.getsize(path) / 1e6:.1f} MB")
    json.dump(index, open(os.path.join(out_dir, "index.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
