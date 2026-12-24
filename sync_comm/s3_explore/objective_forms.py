import json, glob, collections, numpy as np, os, warnings
warnings.filterwarnings("ignore")
R = "/home/yandabao/socialrl/sync_comm/results"
runs = sorted(glob.glob(R+"/s3_fair/ckpt/*") + glob.glob(R+"/s3_mean/ckpt/*"))
def z(v):
    s = v.std(); return None if s == 0 else (v-v.mean())/s
for p in runs:
    name = os.path.basename(p); env = open(p+"/run.env").read() if os.path.exists(p+"/run.env") else ""
    g = collections.defaultdict(list); st = collections.defaultdict(list)
    for l in open(p+"/teams/train_teams.jsonl"):
        r = json.loads(l)
        g[(r["step"], r["uid"])].append((r["mean_success"], r["coverage"], r["team_success"], r["token_frac"]))
        st[r["step"]].append((r["mean_success"], r["coverage"], r["team_success"], r["token_frac"]))
    S = sorted(st); K = len(next(iter(g.values())))
    seg = lambda ss: np.array([t for s in ss for t in st[s]]).mean(0)
    a, b = seg(S[:5]), seg(S[-5:]); q = [seg(S[i:i+10]) for i in range(0, len(S)-9, 10)]
    print(f"\n== {name}  steps {len(S)}  teams/group {K}")
    print("  first 5 steps: x %.3f y %.3f any %.3f tok %.2f | last 5: x %.3f y %.3f any %.3f tok %.2f | dx %+.3f dy %+.3f d(x-y) %+.3f" % (*a, *b, b[0]-a[0], b[1]-a[1], (b[0]-b[1])-(a[0]-a[1])))
    print("  per 10 steps (x,y): " + "  ".join("%.2f,%.2f" % (v[0], v[1]) for v in q))
    AB = []; AM = []; BM = []; split = []; free = []; yx = []
    for v in g.values():
        v = np.array(v); x, y = v[:, 0], v[:, 1]; A, B = x*y, .5*x+.5*y
        yx.append((y > x + 1e-9).mean()); free.append(len({(i, j) for i, j in zip(x, y)}) > len(set(x)))
        if z(A) is not None and z(B) is not None:
            AB.append(np.corrcoef(A, B)[0, 1]); split.append(any(((A[i]-A[j])*(B[i]-B[j]) < 0) for i in range(len(x)) for j in range(i)))
            if z(x) is not None: AM.append(np.corrcoef(A, x)[0, 1]); BM.append(np.corrcoef(B, x)[0, 1])
    print("  groups %d: diversity varies at fixed x in %.2f; r(A,B) %.3f; strict order flips in %.3f of groups; r(A,x) %.3f r(B,x) %.3f; teams with y>x %.3f; groups with no variation in A or B %.2f" % (len(g), np.mean(free), np.mean(AB), np.mean(split), np.nanmean(AM), np.nanmean(BM), np.mean(yx), 1-len(AB)/len(g)))
