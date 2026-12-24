"""Uncertainty of the judge comparison: bootstrap over teams. (1) bench natural pairs (223 blind-labelled), (2) h200 raw pairs vs DeepSeek labels.
Usage: python compare.py OUT_DIR NAME_A NAME_B ..."""
import collections, itertools, json, os, sys
import numpy as np
SC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, f"{SC}/judge_bench"); os.environ.setdefault("LABELS", "full_labels_b*.json"); import score2
O, names = sys.argv[1], sys.argv[2:]; rng = np.random.default_rng(0)
A = {(a["tag"], a["id"]): a for a in map(json.loads, open(f"{SC}/results/s3_math/h200_dec19/transcripts/audit_full.jsonl"))}
def bench(n):
    f, _ = score2.splitter([json.loads(l) for l in open(f"{O}/bench_{n}.jsonl")]); D = collections.defaultdict(list)
    for i, x, y, same, *_ in score2.NAT: D[i].append((same, f(i, x, y)))
    return D
def h200(n):
    D = collections.defaultdict(list)
    for r in map(json.loads, open(f"{O}/h200_{n}.jsonl")):
        t, i, v = r["id"].split("|"); a = A.get((t, i)); g = r["groups"]
        if v != "raw" or not a: continue
        d = a["method_of_each"]
        for x, y in itertools.combinations(range(4), 2):
            if d[x] and d[y]: D[i + t].append((d[x] == d[y], g is None or g[x] != g[y]))
    return D
def ba(D, ks):
    p = [q for k in ks for q in D[k]]; s = np.mean([b for a, b in p if a]); d = np.mean([b for a, b in p if not a]); return (d + 1 - s) / 2
for title, fn in (("bench real transcripts, blind labels", bench), ("h200 raw, DeepSeek labels", h200)):
    X = {}
    for n in names:
        try: X[n] = fn(n)
        except FileNotFoundError: pass
    if not X: continue
    ks = sorted(set.intersection(*(set(v) for v in X.values()))); B = [[ks[j] for j in rng.integers(0, len(ks), len(ks))] for _ in range(1000)]; S = {n: np.array([ba(X[n], b) for b in B]) for n in X}
    print(title, len(ks), "teams"); ref = names[0]
    for n in X: print(f"  {n:18s} BA {ba(X[n], ks):.3f} [{np.percentile(S[n], 2.5):.3f}, {np.percentile(S[n], 97.5):.3f}]" + ("" if n == ref or ref not in S else f"   minus {ref}: {ba(X[n], ks) - ba(X[ref], ks):+.3f} [{np.percentile(S[n] - S[ref], 2.5):+.3f}, {np.percentile(S[n] - S[ref], 97.5):+.3f}]"))
