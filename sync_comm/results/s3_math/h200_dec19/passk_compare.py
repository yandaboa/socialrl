"""pass@K on the 300 held-out Polaris problems for the Dec 19 H200 runs (16 teams per problem, s3_math/passk.py output in
~/models/s3math_rl/h200_dec19/passk/<tag>/polaris_test_passk.json): table with paired differences diversity - normal MARL
(standard error over problems), and fig_passk.{png,pdf}. Usage: python passk_compare.py"""
import json, math, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk"); HERE = os.path.dirname(os.path.abspath(__file__)); KS = [1, 2, 4, 8, 16]
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix", "font.size": 9,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
                     "legend.fontsize": 8.5, "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.2, "axes.axisbelow": True, "lines.linewidth": 1.5})
TAGS = {"h_sft": ("SFT start", "#7A8791", "-"), "h_poly100": (r"$s_{\mathrm{poly}}$ step 100", "#E69F00", "--"), "h_poly200": (r"$s_{\mathrm{poly}}$ step 200", "#E69F00", "-"),
        "h_any100": (r"$s^3$ step 100", "#0B5A94", "--"), "h_any200": (r"$s^3$ step 200", "#0B5A94", "-")}
strata = json.load(open(os.path.join(HERE, "../../../s3_math/data/rl/train_difficulty_index.json")))["heldout_counts"]      # correct base-model agents of 4, per held-out problem

def load(tag):
    p = f"{D}/{tag}/polaris_test_passk.json"
    return json.load(open(p)) if os.path.exists(p) else None
def per_problem(j, k):       # problem -> pass@k teams, from the number of the 16 teams with a correct agent
    n = j["teams_per_problem"]; return {i: 1.0 - math.comb(n - v["teams_ok"], k) / math.comb(n, k) for i, v in j["per_problem"].items()}
def ms(x):
    x = np.asarray(x, float); return x.mean(), x.std(ddof=1) / len(x) ** 0.5

R = {t: load(t) for t in TAGS}; R = {t: j for t, j in R.items() if j}
print("| checkpoint | " + " | ".join(f"{k} team{'s' if k > 1 else ''}" for k in KS) + " | agent accuracy | approaches per team | teams with 2+ correct approaches | tokens per agent |\n|---|" + "---|" * (len(KS) + 4))
for t, j in R.items():
    d = j["diversity"]; print(f"| {t} | " + " | ".join(f"{ms(list(per_problem(j, k).values()))[0]:.3f}" for k in KS) + f" | {j['agent_accuracy']:.3f} | {d['approaches_all']:.2f} | {d['share_2plus_correct_approaches']:.3f} | {j['tokens_per_agent']:.0f} |")
def group(i):
    c = strata.get(i.split("/")[-1], strata.get(i)); return None if c is None else ("hard" if c == 0 else "medium" if c <= 2 else "easy")
for a, b in (("h_poly100", "h_any100"), ("h_poly200", "h_any200"), ("h_poly200", "h_poly100"), ("h_any200", "h_any100"), ("h_poly200", "h_sft"), ("h_any200", "h_sft")):
    if a not in R or b not in R: continue
    for g in ("all", "hard"):
        out = []
        for k in KS:
            pa, pb = per_problem(R[a], k), per_problem(R[b], k); ids = [i for i in pa if i in pb and (g == "all" or group(i) == g)]
            m, s = ms([pa[i] - pb[i] for i in ids]); out.append(f"{m:+.3f} ({s:.3f})")
        print(f"paired {a} - {b} [{g}, {len(ids)} problems], K = {KS}: " + "  ".join(out))

fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.1))
for ax, g, title in ((axes[0], "all", "Held-out Polaris, all 300 problems"), (axes[1], "hard", "Hard problems (no base-model agent of 4 correct)")):
    for t, (label, col, ls) in TAGS.items():
        if t not in R: continue
        ys = []
        for k in KS:
            p = per_problem(R[t], k); ys.append(np.mean([v for i, v in p.items() if g == "all" or group(i) == g]))
        ax.plot(KS, ys, color=col, linestyle=ls, marker="o", markersize=3.5, label=label)
    ax.set_xscale("log", base=2); ax.set_xticks(KS); ax.set_xticklabels([str(k) for k in KS]); ax.set_xlabel("Teams per problem (K)"); ax.set_ylabel("pass@K"); ax.set_title(title)
axes[0].legend(loc="lower right")
fig.tight_layout(); fig.savefig(f"{HERE}/fig_passk.png"); fig.savefig(f"{HERE}/fig_passk.pdf")
