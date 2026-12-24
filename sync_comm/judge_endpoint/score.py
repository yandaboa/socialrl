"""Score judge outputs. bench_*.jsonl (items_fullbench) against the blind and constructed labels of judge_bench; h200_*.jsonl (items.jsonl) against
DeepSeek's per-solution method labels on the same teams (audit_full.jsonl) and as mean approaches per team. Usage: python score.py OUT_DIR"""
import collections, glob, itertools, json, os, sys
import numpy as np
SC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, f"{SC}/judge_bench"); os.environ.setdefault("LABELS", "full_labels_b*.json"); import score2
A = {(a["tag"], a["id"]): a for a in map(json.loads, open(f"{SC}/results/s3_math/h200_dec19/transcripts/audit_full.jsonl"))}
O = sys.argv[1]
print("bench: labels on full-length solutions; BA = balanced accuracy, 0.5 is chance")
for f in sorted(glob.glob(f"{O}/bench_*.jsonl")):
    rows = [json.loads(l) for l in open(f)]; m = score2.metrics(rows); s = json.load(open(f + ".summary"))
    print(f"{os.path.basename(f)[6:-6]:26s} real BA {m['nat_ba']:.3f} same->split {m['nat_fpr']:.2f} diff->split {m['nat_tpr']:.2f} | constructed BA {m['ctrl_ba']:.3f} | ok {s['ok']}/{s['items']} wall {s['wall']}s in/team {s['tin'] / s['items']:.0f} out/team {s['tout'] / s['items']:.0f}")
print("\nh200 teams: approaches per team by checkpoint, and pairs vs DeepSeek labels")
for f in sorted(glob.glob(f"{O}/h200_*.jsonl")):
    by = collections.defaultdict(list); cc = collections.defaultdict(list); P = collections.defaultdict(list)
    for r in map(json.loads, open(f)):
        t, i, v = r["id"].split("|"); g = r["groups"]
        if g is None: P[(v, "fail")].append(1); continue
        by[(v, t)].append(len({x for x in g if x != 100})); a = A.get((t, i))
        if not a: continue
        d = a["method_of_each"]; cc[(v, t)].append(len({x for x, c in zip(g, a["correct"]) if c and x != 100}) if any(a["correct"]) else np.nan)
        for x, y in itertools.combinations(range(4), 2):
            if d[x] and d[y]: P[(v, d[x] == d[y])].append(g[x] != g[y])
    for v in ("raw", "mask"):
        if not any(k[0] == v for k in by): continue
        ts = ("h_sft", "h_poly100", "h_poly200", "h_any100", "h_any200"); s, d = np.mean(P[(v, True)]), np.mean(P[(v, False)])
        print(f"{os.path.basename(f)[5:-6]:22s} {v:4s} " + " ".join(f"{t[2:]} {np.mean(by[(v, t)]):.2f}" for t in ts if by[(v, t)]) + f" | BA vs DeepSeek {(d + 1 - s) / 2:.3f} same->split {s:.2f} diff->split {d:.2f} | among correct: " + " ".join(f"{t[2:]} {np.nanmean(cc[(v, t)]):.2f}" for t in ts if cc[(v, t)]) + f" | failed {len(P[(v, 'fail')])}")
