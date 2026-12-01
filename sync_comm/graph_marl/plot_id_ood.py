"""Grouped bar chart: team success in distribution vs out of distribution, per policy, from the 200-maze final evals.
One panel per experiment; groups = eval split (in-distribution first), bars = policy. Error bars: binomial standard error.
Usage: python plot_id_ood.py [RESULTS_DIR] [--out FIG.png]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analyze import analyze_final

R = next((a for a in sys.argv[1:] if os.path.isdir(a)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "../results/graph_marl"))
out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else f"{R}/fig_id_vs_ood.png"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
COL = {"pretrained": "#a3a3a3", "team": "#257de0", "poly": "#f47230", "div": "#00b894", "polyb": "#f2a600"}     # colour follows the policy in every figure


def rows(d, exp):
    n = int(open(f"{d}/DONE").read().split(",")[1].split()[0])
    return {r["split"]: r for r in analyze_final(d, exp, n)}


PANELS = [
    ("Experiment A: maze exploration, trained with all 9 dead ends as exits", "A",
     [("pretrained", "Pretrained", f"{R}/pretrained/final_eval_A"), ("team", "Team reward (step 40)", f"{R}/A_full_team_s1/final_eval"),
      ("poly", "Poly (step 200)", f"{R}/A_full_poly_s1/final_eval"), ("div", "Div (step 160)", f"{R}/A_full_div_s1/final_eval")],
     [("d9", "All exits\n(in distribution)"), ("d1", "One exit"), ("depth3", "Deeper maze"), ("b4", "Branching 4"), ("b2", "Branching 2"), ("irregular", "Irregular tree")]),
    ("Experiment B: math-gated maze, trained with all exits open", "B",
     [("pretrained", "Pretrained", f"{R}/pretrained/final_eval_B"), ("team", "Team reward (step 120)", f"{R}/B_full_team_s1/final_eval"),
      ("poly", "Poly, distinct dead ends (step 140)", f"{R}/B_full_poly_term_s1/final_eval"), ("polyb", "Poly, distinct root branches (step 140)", f"{R}/B_full_poly_branch_s1/final_eval"),
      ("div", "Div (step 140)", f"{R}/B_full_div_s1/final_eval")],
     [("id", "All exits\n(in distribution)"), ("easy_blocked", "Addition exits\nblocked"), ("sparse", "One exit"), ("difficulty", "Larger\noperands"), ("compositional", "Mixed families\non a path")]),
]
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "axes.edgecolor": GRID, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.labelcolor": INK2})
fig, axes = plt.subplots(2, 1, figsize=(12, 8.6), dpi=150)
for ax, (title, exp, pols, splits) in zip(axes, PANELS):
    data = [(key, label, rows(d, exp)) for key, label, d in pols]
    w = 0.8 / len(data)
    for j, (key, label, r) in enumerate(data):
        xs = [i - 0.4 + w * (j + 0.5) for i in range(len(splits))]
        ys = [r[s]["team_success"] for s, _ in splits]; es = [r[s]["team_success_se"] for s, _ in splits]
        ax.bar(xs, ys, width=w - 0.025, color=COL[key], label=label, zorder=3, linewidth=0)          # gap between neighbours via the narrower width
        ax.errorbar(xs, ys, yerr=es, fmt="none", ecolor=INK, elinewidth=0.9, capsize=2, zorder=4)
        for x, y, e in zip(xs, ys, es):
            ax.annotate(f"{y:.2f}", (x, y + e), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7.5 if len(data) <= 4 else 6.8, color=INK2)
    ax.axvline(0.5, color="#bdbdbd", lw=1, ls=(0, (4, 3)), zorder=1)
    ax.annotate("in distribution", (0.0, 1.17), ha="center", fontsize=8.5, color=INK2); ax.annotate("out of distribution  →", (0.56, 1.17), ha="left", fontsize=8.5, color=INK2)
    ax.set_xticks(range(len(splits))); ax.set_xticklabels([l for _, l in splits]); ax.set_ylim(0, 1.24); ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0]); ax.set_xlim(-0.55, len(splits) - 0.45)
    ax.set_ylabel("team success"); ax.set_title(title, loc="left", fontsize=11, color=INK, pad=30)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(axis="x", length=0)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.005, 1.0), ncol=len(data), frameon=False, fontsize=9, handlelength=1.2, columnspacing=1.4)
fig.suptitle("Team success in and out of distribution (one seed, 200 held-out mazes per bar, ±1 standard error)", x=0.02, y=0.995, ha="left", fontsize=12.5, color=INK)
fig.tight_layout(rect=(0, 0, 1, 0.97), h_pad=2.2)
fig.savefig(out, facecolor="white"); print("wrote", out)
