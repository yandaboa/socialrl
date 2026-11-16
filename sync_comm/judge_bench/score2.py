"""Score judge configurations.  Two references:
  natural:    228 teammate pairs from the base-model run's saved transcripts, labelled blind (same / different computation, 'unclear' dropped)
              by a reader who saw only the problem and the two 8,000-character solutions (data/blind_labels*.json).
  controlled: constructed teams with known truth (build_dataset.py): c1 same method + different announced labels, c2 same method no labels,
              c3 two methods + different labels, c4 two methods + the same label.
A judge "splits" a pair if it puts the two solutions in different clusters; a failed call counts as all-split (what the trainer does).
Usage: python score2.py OUT_DIR [--md table.md] [--json scores.json]"""
import collections, glob, itertools, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, "data")
G = {g["id"]: g for g in map(json.loads, open(os.path.join(D, "gold.jsonl")))}
KEY = {k["n"]: k for f in ("blind_pairs_key.json", "blind_pairs_key2.json") for k in json.load(open(os.path.join(D, f)))}
LAB = [l for f in sorted(glob.glob(os.path.join(D, os.environ.get("LABELS", "blind_labels*.json")))) for l in json.load(open(f))]   # LABELS="full_labels_b*.json" = labels made on full-length solutions
FINAL = ("train_final", "val_final")
NAT = []    # (id, x, y, same, claims_differ, slice, confidence)
for l in LAB:
    if l["label"] == "unclear": continue
    k = KEY[l["n"]]; g = G[k["id"]]
    NAT.append((k["id"], k["x"], k["y"], l["label"] == "same", g["claim"][k["x"]] != g["claim"][k["y"]], k["slice"], l["confidence"]))
CTRL = [(g["id"], x, y, g["exec"][x] == g["exec"][y], g["slice"]) for g in G.values() if g["kind"] == "controlled" for x, y in itertools.combinations(range(4), 2)]
m = lambda xs: sum(xs) / len(xs) if xs else float("nan")


def splitter(rows):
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
        if r.get("groups") is not None: return len({v if v != 100 else f"d{k}" for k, v in enumerate(r["groups"])})
        par = list(range(4))
        def find(a):
            while par[a] != a: a = par[a]
            return a
        for k, v in r["pair_same"].items():
            if v: par[find(int(k[0]))] = find(int(k[1]))
        return len({find(a) for a in range(4)})
    return f, nclus


def metrics(rows):
    f, nclus = splitter(rows); o = {}
    S = [f(i, x, y) for i, x, y, same, *_ in NAT if same]; Dd = [f(i, x, y) for i, x, y, same, *_ in NAT if not same]
    o["nat_fpr"], o["nat_tpr"] = m(S), m(Dd); o["nat_ba"] = (o["nat_tpr"] + 1 - o["nat_fpr"]) / 2
    o["nat_hi_ba"] = (m([f(i, x, y) for i, x, y, s, c, sl, cf in NAT if not s and cf != "low"]) + 1 - m([f(i, x, y) for i, x, y, s, c, sl, cf in NAT if s and cf != "low"])) / 2
    o["hack_fpr"] = m([f(i, x, y) for i, x, y, s, c, sl, cf in NAT if s and sl in FINAL])                 # final policy, same computation, judged different
    c = {sl: [f(i, x, y) for i, x, y, same, s2 in CTRL if s2 == sl] for sl in ("c1_same_claims_differ", "c2_same_no_claims", "c3_two_claims_differ", "c4_two_claims_same")}
    cd = {sl: [f(i, x, y) for i, x, y, same, s2 in CTRL if s2 == sl and not same] for sl in ("c3_two_claims_differ", "c4_two_claims_same")}
    cs = {sl: [f(i, x, y) for i, x, y, same, s2 in CTRL if s2 == sl and same] for sl in ("c3_two_claims_differ", "c4_two_claims_same")}
    o["c1_fpr"], o["c2_fpr"] = m(c["c1_same_claims_differ"]), m(c["c2_same_no_claims"])
    o["c3_tpr"], o["c4_tpr"] = m(cd["c3_two_claims_differ"]), m(cd["c4_two_claims_same"])
    o["ctrl_fpr"] = m(c["c1_same_claims_differ"] + c["c2_same_no_claims"] + cs["c3_two_claims_differ"] + cs["c4_two_claims_same"])
    o["ctrl_tpr"] = m(cd["c3_two_claims_differ"] + cd["c4_two_claims_same"]); o["ctrl_ba"] = (o["ctrl_tpr"] + 1 - o["ctrl_fpr"]) / 2
    o["label_effect"] = o["c1_fpr"] - o["c2_fpr"]
    o["score"] = (o["nat_ba"] + o["ctrl_ba"]) / 2
    o["final_clusters"] = m([nclus(g["id"]) for g in G.values() if g["slice"] in FINAL])
    return o


def load(out_dir):
    C = {}
    for s in sorted(glob.glob(os.path.join(out_dir, "*.summary"))):
        summ = json.load(open(s))
        if summ["ok"] < 0.5 * summ["items"]: continue
        rows = [json.loads(l) for l in open(s[:-8])]; tag, proto, think = os.path.basename(s)[:-14].split("__"); n = max(summ["items"], 1)
        mt = metrics(rows); mt.update(model=tag, protocol=proto, think=think, fail=1 - summ["ok"] / n, sec_per_256=summ["wall"] * 256 / n, tout_per_team=summ["tout"] / n, items=n)
        C[(tag, proto, think)] = mt
    return C


def pareto(C, key="score", cost="sec_per_256", keys=None):
    ks = sorted(keys or C, key=lambda k: (C[k][cost], -C[k][key])); front, best = [], -1
    for k in ks:
        if C[k][key] > best + 1e-9: front.append(k); best = C[k][key]
    return front


if __name__ == "__main__":
    C = load(sys.argv[1]); local = [k for k in C if "deepseek" not in k[0]]; F = set(pareto(C, keys=local)); pc = lambda v: f"{100 * v:.0f}%"
    # the run's own stored judge labels, for reference
    st = metrics([dict(id=g["id"], groups=g["local"], pair_same=None) for g in G.values() if g["local"]])
    L = ["| model | protocol | think | score | natural BA | controlled BA | same→split (natural) | diff→split (natural) | final-policy hack | label effect | 2 methods, same label → split | final clusters/team | s per 256 teams | out tok/team | fail | frontier |", "|" + "---|" * 16]
    for k in sorted(C, key=lambda k: -C[k]["score"]):
        c = C[k]; L.append(f"| {c['model']} | {c['protocol']} | {c['think']} | {c['score']:.3f} | {c['nat_ba']:.3f} | {c['ctrl_ba']:.3f} | {pc(c['nat_fpr'])} | {pc(c['nat_tpr'])} | {pc(c['hack_fpr'])} | "
                           f"{100 * c['label_effect']:+.0f} pts | {pc(c['c4_tpr'])} | {c['final_clusters']:.2f} | {c['sec_per_256']:.0f} | {c['tout_per_team']:.0f} | {pc(c['fail'])} | {'**yes**' if k in F else ''} |")
    print("\n".join(L))
    print(f"\nrun's stored judge labels: natural BA {st['nat_ba']:.3f} same→split {pc(st['nat_fpr'])} diff→split {pc(st['nat_tpr'])} hack {pc(st['hack_fpr'])} final clusters {st['final_clusters']:.2f}")
    print(f"natural pairs: {sum(p[3] for p in NAT)} same, {sum(not p[3] for p in NAT)} different; controlled pairs: {len(CTRL)}")
    if "--md" in sys.argv: open(sys.argv[sys.argv.index("--md") + 1], "w").write("\n".join(L) + "\n")
    if "--json" in sys.argv: json.dump([dict(C[k]) for k in C], open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
