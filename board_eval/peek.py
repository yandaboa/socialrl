import pickle, re, sys
import numpy as np
d = pickle.load(open(sys.argv[1], "rb"))
r = d[0]; print("PROBLEM:", r["problem"][:200]); print("GT:", r["gt"])
for i in range(8):
    print("[%d] %r" % (i + 1, r["plans"][i][:230]))
for t in range(2):
    box = [re.findall(r"\\boxed\{([^}]*)\}", x)[-1:] for x in r["texts"][t * 8:(t + 1) * 8]]
    print("team", t, "answers:", [b[0] if b else None for b in box], "lens", r["lens"][t * 8:(t + 1) * 8])
pl = [len(p.split()) for x in d for p in x["plans"]]
print("plan words: mean %.0f, p90 %.0f" % (np.mean(pl), np.percentile(pl, 90)))
