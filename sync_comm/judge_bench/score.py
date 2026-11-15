"""Score judge configurations against the benchmark gold and print the table / Pareto frontier.
Usage: python score.py OUT_DIR [--md report_table.md] [--json scores.json]
A judge's decision for a pair of teammates is "split" (different clusters) or "merged".  A failed call counts as all-split, which is what the trainer does."""
import collections, glob, itertools, json, os, sys
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"); G = {g["id"]: g for g in map(json.loads, open(os.path.join(D, "gold.jsonl")))}
FINAL, EARLY = ("train_final", "val_final"), ("train_early", "val_early")


def gold_pairs():
    """(id, x, y, same_computation, claims_differ, slice, kind); natural pairs only where both DeepSeek passes agree and neither solution is 'none' work."""
    out = []
    for g in G.values():
        for x, y in itertools.combinations(range(4), 2):
            same = g["exec"][x] == g["exec"][y]
            if g["kind"] == "natural":
                if g["exec2"] is None or (g["exec2"][x] == g["exec2"][y]) != same or "none" in (g["work"][x], g["work"][y]): continue
            out.append((g["id"], x, y, same, g["claim"][x] != g["claim"][y], g["slice"], g["kind"]))
    return out
GP = gold_pairs()


def split_fn(rows):
    R = {r["id"]: r for r in rows}
    def f(i, x, y):
        r = R.get(i)
        if r is None: return True
        if r.get("pair_same") is not None: return not r["pair_same"][f"{x}{y}"]
        if r.get("groups") is None: return True
        g = r["groups"]; return g[x] != g[y] or g[x] == 100
    def nclus(i):
        r = R.get(i)
        if r is None or (r.get("groups") is None and r.get("pair_same") is None): return 4
        if r.get("groups") is not None: g = [v if v != 100 else f"d{k}" for k, v in enumerate(r["groups"])]; return len(set(g))
        par = list(range(4))
        def find(a):
            while par[a] != a: a = par[a]
            return a
        for k, v in r["pair_same"].items():
            if v: par[find(int(k[0]))] = find(int(k[1]))
        return len({find(a) for a in range(4)})
    return f, nclus


def metrics(rows):
    f, nclus = split_fn(rows); m = lambda xs: sum(xs) / len(xs) if xs else float("nan")
    def rates(sel):
        P = [(f(i, x, y), same) for (i, x, y, same, cd, sl, kd) in GP if sel(same, cd, sl, kd)]
        fpr = m([s for s, same in P if same]); tpr = m([s for s, same in P if not same]); return fpr, tpr, (tpr + 1 - fpr) / 2, len(P)
    o = {}
    o["nat_fpr"], o["nat_tpr"], o["nat_ba"], o["nat_n"] = rates(lambda s, c, sl, k: k == "natural")
    o["final_fpr"], o["final_tpr"], o["final_ba"], _ = rates(lambda s, c, sl, k: sl in FINAL)
    o["early_fpr"], o["early_tpr"], o["early_ba"], _ = rates(lambda s, c, sl, k: sl in EARLY)
    o["hack_fpr"] = rates(lambda s, c, sl, k: sl in FINAL and s and c)[0]                    # final policy: same computation, different claims, judged different
    o["ctrl_fpr"], o["ctrl_tpr"], o["ctrl_ba"], o["ctrl_n"] = rates(lambda s, c, sl, k: k == "controlled")
    o["c1_fpr"] = rates(lambda s, c, sl, k: sl == "c1_same_claims_differ")[0]; o["c2_fpr"] = rates(lambda s, c, sl, k: sl == "c2_same_no_claims")[0]
    o["c3_tpr"] = rates(lambda s, c, sl, k: sl == "c3_two_claims_differ")[1]; o["c4_tpr"] = rates(lambda s, c, sl, k: sl == "c4_two_claims_same")[1]
    o["label_effect"] = o["c1_fpr"] - o["c2_fpr"]                                           # extra splitting caused purely by announced labels
    o["score"] = (o["nat_ba"] + o["ctrl_ba"]) / 2
    fin = [g for g in G.values() if g["slice"] in FINAL]; o["final_clusters"] = m([nclus(g["id"]) for g in fin]); o["final_gold_groups"] = m([len(set(g["exec"])) for g in fin])
    return o


def load(out_dir):
    C = {}
    for s in sorted(glob.glob(os.path.join(out_dir, "*.summary"))):
        summ = json.load(open(s))
        if summ["ok"] < 0.5 * summ["items"]: continue      # server crashed or the model could not do the protocol at all
        rows = [json.loads(l) for l in open(s[:-8])]; tag, proto, think = os.path.basename(s)[:-14].split("__")
        mt = metrics(rows); n = max(summ["items"], 1)
        mt.update(model=tag, protocol=proto, think=think, fail=1 - summ["ok"] / n, sec_per_256=summ["wall"] * 256 / n, tout_per_team=summ["tout"] / n, tin_per_team=summ["tin"] / n, items=summ["items"])
        C[(tag, proto, think)] = mt
    return C


def pareto(C, key="score", cost="sec_per_256"):
    ks = sorted(C, key=lambda k: (C[k][cost], -C[k][key])); front, best = [], -1
    for k in ks:
        if C[k][key] > best + 1e-9: front.append(k); best = C[k][key]
    return front


if __name__ == "__main__":
    C = load(sys.argv[1]); F = set(pareto(C)); pc = lambda v: f"{100 * v:.0f}%"
    hdr = "| model | protocol | think | score | natural BA | controlled BA | hack rate | label effect | same→split | diff→split | final clusters | s per 256 teams | fail | frontier |"
    L = [hdr, "|" + "---|" * 14]
    for k in sorted(C, key=lambda k: -C[k]["score"]):
        c = C[k]; L.append(f"| {c['model']} | {c['protocol']} | {c['think']} | {c['score']:.3f} | {c['nat_ba']:.3f} | {c['ctrl_ba']:.3f} | {pc(c['hack_fpr'])} | {100 * c['label_effect']:+.0f} pts | {pc(c['nat_fpr'])} | {pc(c['nat_tpr'])} | "
                           f"{c['final_clusters']:.2f} | {c['sec_per_256']:.0f} | {pc(c['fail'])} | {'yes' if k in F else ''} |")
    print("\n".join(L)); print(f"\ngold pairs: natural {sum(k[6] == 'natural' for k in GP)}, controlled {sum(k[6] == 'controlled' for k in GP)}")
    if "--md" in sys.argv: open(sys.argv[sys.argv.index("--md") + 1], "w").write("\n".join(L) + "\n")
    if "--json" in sys.argv: json.dump([C[k] for k in C], open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
