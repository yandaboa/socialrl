import json, sys, collections, numpy as np, warnings
warnings.filterwarnings("ignore")
for run in sys.argv[1:]:
    g = collections.defaultdict(list)
    for l in open(f"/home/yandabao/models/s3math_rl/logs/{run}/teams/train_teams.jsonl"):
        r = json.loads(l)
        if r.get("kind") == "train" and r.get("judged"): g[(r["step"], r["problem_uid"])].append((round(r["acc"]*4), r["clusters_correct"] if r["acc"] else 0, r["clusters"]))
    g = {k: np.array(v, float) for k, v in g.items() if len(v) == 8}
    T = np.concatenate(list(g.values())); print(f"\n== {run}: {len(T)} teams")
    print("  mean distinct approaches: all %.2f, among correct %.2f (teams with 1+ correct: all %.2f, correct %.2f); teams with all-count > correct agents: %.3f; all-fail teams: %.3f with %.2f approaches" % (T[:,2].mean(), T[:,1].mean(), T[T[:,0]>0][:,2].mean(), T[T[:,0]>0][:,1].mean(), (T[:,2] > T[:,0]).mean(), (T[:,0]==0).mean(), T[T[:,0]==0][:,2].mean()))
    c = lambda a, b: np.corrcoef(a, b)[0, 1] if a.std() > 0 and b.std() > 0 else np.nan
    out = collections.defaultdict(list); X = []; Y = collections.defaultdict(list)
    for v in g.values():
        x, yc, ya = v[:,0]/4, v[:,1]/4, v[:,2]/4
        S = dict(Ac=x*yc, Aa=x*ya, Bc=.5*x+.5*yc, Ba=.5*x+.5*ya, acc=x)
        for p, q in (("Aa","Ba"), ("Ac","Bc"), ("Aa","Ac"), ("Ba","Bc"), ("Aa","acc"), ("Ba","acc"), ("Ac","acc")): out[p+","+q].append(c(S[p], S[q]))
        out["flip all-count"].append(any((S["Aa"][i]-S["Aa"][j])*(S["Ba"][i]-S["Ba"][j]) < 0 for i in range(8) for j in range(i)))
        out["best team differs"].append(set(np.flatnonzero(S["Aa"]==S["Aa"].max())).isdisjoint(np.flatnonzero(S["Ba"]==S["Ba"].max())))
        if S["Aa"].std() > 0 and S["Ba"].std() > 0:
            X += list(np.c_[x-x.mean(), ya-ya.mean()])
            for k in ("Aa", "Ba"): Y[k] += list((S[k]-S[k].mean())/S[k].std())
    print("  " + "; ".join("%s %.3f" % (k, np.nanmean(v)) for k, v in out.items()))
    for k in ("Aa", "Ba"):
        w = np.linalg.lstsq(np.array(X), np.array(Y[k]), rcond=None)[0]; print("  fitted weights of standardized %s on (accuracy, all-count diversity): %.2f, %.2f" % (k, *w))
    xb = np.array([v[:,0].mean()/4 for v in g.values()]); 
    for lo, hi in ((0,.2),(.2,.8),(.8,1.01)):
        m = (xb >= lo) & (xb < hi); vs = [v for v, mm in zip(g.values(), m) if mm]
        print("  groups with mean accuracy %.1f-%.1f (%d): r(A,B) %.3f, r(A,acc) %.3f, r(B,acc) %.3f, mean x/y_all %.2f" % (lo, min(hi,1), m.sum(), np.nanmean(np.array(out["Aa,Ba"])[m]), np.nanmean(np.array(out["Aa,acc"])[m]), np.nanmean(np.array(out["Ba,acc"])[m]), np.mean([v[:,0].mean()/v[:,2].mean() for v in vs])))
