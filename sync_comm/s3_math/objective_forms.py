import json, sys, collections, numpy as np
def load(run):
    g = collections.defaultdict(list)
    for l in open(f"/home/yandabao/models/s3math_rl/logs/{run}/teams/train_teams.jsonl"):
        r = json.loads(l)
        if r.get("kind") != "train" or not r.get("judged"): continue
        c = int(round(r["acc"]*4)); d = int(r["clusters_correct"]) if c else 0
        g[(r["step"], r["problem_uid"])].append((c, d, r["len_frac"]))
    return {k: v for k, v in g.items() if len(v) == 8}
def z(v): 
    s = v.std(); return None if s == 0 else (v - v.mean())/s
for run in sys.argv[1:]:
    g = load(run); print(f"\n== {run}: {len(g)} groups of 8 teams")
    cd = collections.Counter((c, d) for v in g.values() for c, d, _ in v); n = sum(cd.values())
    print("share of teams by (correct c, distinct d):")
    for c in range(5): print("  c=%d " % c + "  ".join("d=%d %.3f" % (d, cd[(c, d)]/n) for d in range(0, c+1) if cd[(c, d)]))
    lam = [c/(c+d) for (c, d), k in cd.items() for _ in range(k) if c]
    red = np.mean([c-d >= 2 for (c, d), k in cd.items() for _ in range(k)])
    print("teams with c-d>=2 (A prefers trading a correct agent for an approach): %.3f ; mean A-equivalent diversity weight x/(x+y) over teams with c>0: %.3f" % (red, np.mean(lam)))
    rows = collections.defaultdict(list)
    for (step, _), v in g.items():
        c = np.array([t[0] for t in v], float); d = np.array([t[1] for t in v], float); x, y = c/4, d/4
        A, B, ACC, DIV = x*y, .5*x+.5*y, x, .5*(c > 0)+.5*y
        zs = {k: z(a) for k, a in dict(A=A, B=B, ACC=ACC, DIV=DIV).items()}
        xb, yb = x.mean(), y.mean()
        b = "all" 
        for b in ("all", "x<.2" if xb < .2 else "x.2-.8" if xb < .8 else "x>.8"):
            R = rows[b]
            R.append(dict(
              sigA=zs["A"] is not None, sigB=zs["B"] is not None, sigACC=zs["ACC"] is not None,
              yfree=len({(a, b2) for a, b2 in zip(c, d)}) > len(set(c)),   # d varies at fixed c somewhere in the group
              AB=np.corrcoef(A, B)[0, 1] if zs["A"] is not None and zs["B"] is not None else np.nan,
              AACC=np.corrcoef(A, ACC)[0, 1] if zs["A"] is not None and zs["ACC"] is not None else np.nan,
              BACC=np.corrcoef(B, ACC)[0, 1] if zs["B"] is not None and zs["ACC"] is not None else np.nan,
              ADIV=np.corrcoef(A, DIV)[0, 1] if zs["A"] is not None and zs["DIV"] is not None else np.nan,
              flip=any((A[i]-A[j])*(B[i]-B[j]) < 0 for i in range(8) for j in range(i)),
              split=any(((A[i] != A[j]) != (B[i] != B[j])) for i in range(8) for j in range(i)),
              ratio=xb/yb if yb > 0 else np.nan,
              # share of variance of each standardized advantage explained by y after regressing on x
              ))
    print("%-8s %6s %9s %9s %9s %9s %9s %9s %9s %9s" % ("bucket", "groups", "d free", "r(A,B)", "r(A,acc)", "r(B,acc)", "r(A,div)", "A,B flip", "tie split", "xbar/ybar"))
    for b in ("all", "x<.2", "x.2-.8", "x>.8"):
        R = rows[b]; m = lambda k: np.nanmean([r[k] for r in R])
        print("%-8s %6d %9.3f %9.3f %9.3f %9.3f %9.3f %9.3f %9.3f %9.2f" % (b, len(R), m("yfree"), m("AB"), m("AACC"), m("BACC"), m("ADIV"), m("flip"), m("split"), m("ratio")))
    # partial weights: regress standardized advantage of A and B on standardized x and the residual of y given x, pooled within-group
    num = collections.defaultdict(float)
    X = []; YA = []; YB = []
    for v in g.values():
        c = np.array([t[0] for t in v], float); d = np.array([t[1] for t in v], float); x, y = c/4, d/4
        a, b = z(x*y), z(.5*x+.5*y)
        if a is None or b is None: continue
        X += list(np.c_[x-x.mean(), y-y.mean()]); YA += list(a); YB += list(b)
    X = np.array(X); 
    for nm, Y in (("A", YA), ("B", YB)):
        w = np.linalg.lstsq(X, np.array(Y), rcond=None)[0]; print("pooled within-group fit of standardized advantage %s on (x - xbar, y - ybar): weights %.2f, %.2f  -> diversity:accuracy = %.2f" % (nm, w[0], w[1], w[1]/w[0]))
    # empirical ease: per-step mean x and y trends
    st = collections.defaultdict(list)
    for (step, _), v in g.items(): st[step] += [(t[0]/4, t[1]/4, (t[1]/t[0]) if t[0] else np.nan) for t in v]
    S = sorted(st); k = len(S)//4
    for nm, ss in (("first quarter", S[:k]), ("last quarter", S[-k:])):
        a = np.array([t for s in ss for t in st[s]]); print("  %s of steps: x %.3f  y %.3f  d/c among teams with c>0 %.3f  distinct per correct-agent-pair: teams c>=2 with d>=2 %.3f" % (nm, a[:, 0].mean(), a[:, 1].mean(), np.nanmean(a[:, 2]), np.mean(a[a[:, 0] >= .5][:, 1] >= .5)))
