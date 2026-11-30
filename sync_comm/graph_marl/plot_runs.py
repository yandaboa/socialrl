"""Eval curves of several maze runs on one figure (small multiples, one metric per panel, shared colours per run).
Usage: python plot_runs.py RUN_DIR [RUN_DIR ...] --out FIG.png [--exp A] [--labels "a|b|c"] [--title TEXT]
Panels (Experiment A): team success with one exit (OOD-sparse), team success with all exits (ID for full-density training),
unique dead ends per team, and agent MI (bits: how much the listed room an agent takes depends on its agent index).
Dashed grey lines: scripted reference teams (assigned / random / all-same) on the same eval mazes."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analyze import analyze
import scripted

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]      # fixed categorical order (dataviz reference palette, light surface)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
args = sys.argv[1:]
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
runs = [a for a in args if os.path.isdir(a)]
exp = opt("--exp", "A")
labels = opt("--labels").split("|") if opt("--labels") else [os.path.basename(r.rstrip("/")) for r in runs]
A = [analyze(r) for r in runs]
if exp == "A":
    PANELS = [("d1", "team_success", "Team success, one exit (OOD-sparse)", (0, 1)), ("d9", "team_success", "Team success, all exits", (0, 1.05)),
              ("d1", "uniq_terminals", "Unique dead ends per team (of 4 agents)", (0.9, 4.1)), ("d1", "agent_mi", "Agent MI at the start room (bits)", (0, 1.6))]
    ref = scripted.evaluate("A", 1500, 4, {}, "terminal")
    REFS = {0: [("assigned", ref["d1"]["assign/team_success"]), ("random", ref["d1"]["random/team_success"]), ("all same", ref["d1"]["same/team_success"])],
            2: [("assigned", 4.0), ("random", ref["d1"]["random/uniq_terminals"]), ("all same", 1.0)]}
else:
    PANELS = [("id", "team_success", "Team success, all exits (ID)", (0, 1.05)), ("easy_blocked", "team_success", "Team success, addition exits blocked (OOD)", (0, 1.05)),
              ("sparse", "team_success", "Team success, one exit (OOD-sparse)", (0, 1)), ("id", "uniq_branches", "Unique families attempted per team", (0.9, 3.1))]
    REFS = {}
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "font.family": "DejaVu Sans"})
fig, axes = plt.subplots(2, 2, figsize=(11, 7.2), dpi=150)
for pi, (ax, (split, key, title, ylim)) in enumerate(zip(axes.ravel(), PANELS)):
    for ri, a in enumerate(A):
        pts = sorted((r["step"], r[key]) for r in a["rows"] if r["kind"] == "val" and r["split"] == split)
        if pts:
            ax.plot(*zip(*pts), color=SERIES[ri], lw=2, marker="o", ms=4, label=labels[ri] if pi == 0 else None, zorder=3)
    prev_y = None
    for name, y in sorted(REFS.get(pi, []), key=lambda t: -t[1]):
        ax.axhline(y, color="#9a9a9a", lw=1, ls=(0, (4, 3)), zorder=1)
        span = ylim[1] - ylim[0]
        ly = y if prev_y is None or prev_y - y > 0.055 * span else prev_y - 0.055 * span      # keep close reference labels from colliding
        ax.annotate(f"{name} {y:.2f}", xy=(1.0, ly), xycoords=("axes fraction", "data"), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
        prev_y = ly
    ax.set_title(title, loc="left", fontsize=10.5, color=INK, pad=8); ax.set_ylim(*ylim); ax.set_xlim(left=0); ax.set_xlabel("training step")
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.suptitle(opt("--title", "Maze exploration: eval curves"), x=0.02, y=0.985, ha="left", fontsize=13, color=INK)
fig.legend(loc="upper left", bbox_to_anchor=(0.02, 0.95), ncol=min(len(A), 4), frameon=False, fontsize=9.5)
fig.tight_layout(rect=(0, 0, 0.94, 0.90))
out = opt("--out", "runs.png"); fig.savefig(out, facecolor="white"); print("wrote", out)
