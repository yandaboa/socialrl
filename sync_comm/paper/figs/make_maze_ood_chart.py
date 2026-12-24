"""Maze bar charts for the talk: team success (%) per objective, one panel in distribution and one out of distribution.
Bars = mean of the runs, dots = single runs.   python make_maze_ood_chart.py
Writes maze_A.png, maze_B.png (two panels each) and maze_{A,B}_{id,ood}.png (single panels)."""
import os, sys, statistics as st
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, "..", "..", "s3_explore"))
from chic import bars, new, save, GREY, GREY2, CORAL, VIOLET
from seeds_report import RUNS, START, load, cell

ARMS = [("SFT\nstart", None, GREY), ("Normal\nMARL", "team", GREY2), ("Average\nsuccess", "mean", GREY2), ("Polychromic", "poly", CORAL), ("Sum", "div", VIOLET)]
TESTS = {"A": {"id": "dense_a2500", "ood": "sparse_a4000"}, "B": {"id": "id_a3000", "ood": "blocked_a3000"}}
NAMES = {"id": "In distribution", "ood": "Out of distribution"}


def values(s, arm, test):
    if arm is None: return [cell(load(*START[s], test))]
    return [v for v in (cell(load(sub, run, test)) for _, sub, run in RUNS[s][arm]) if v is not None]


def panel(ax, s, kind, rename={}):
    vs = [values(s, arm, TESTS[s][kind]) for _, arm, _ in ARMS]
    bars(ax, [rename.get(a, a) for a, _, _ in ARMS], [st.mean(v) for v in vs], [c for _, _, c in ARMS], 100, dots=vs, title=NAMES[kind])


for s in ("A", "B"):
    fig, axes = new(2, w=6.6, h=5.2)
    for ax, kind in zip(axes[0], ("id", "ood")): panel(ax, s, kind)
    save(fig, os.path.join(D, f"maze_{s}.png"))
    for kind in ("id", "ood"):
        fig, axes = new(1, w=6.6, h=5.2, left=0.05, right=0.95); panel(axes[0][0], s, kind); save(fig, os.path.join(D, f"maze_{s}_{kind}.png"))

# both settings on one slide: a row per maze, "Maze A" / "Maze B" as the row titles
from chic import INK
fig, axes = new(2, 2, w=6.6, h=6.0, top=0.85, bottom=0.085, hspace=0.95, wspace=0.12)
for r, s in enumerate(("A", "B")):
    for ax, kind in zip(axes[r], ("id", "ood")): panel(ax, s, kind, {"Normal\nMARL": "s³"})
    p = axes[r][0].get_position()
    fig.text(p.x0, p.y1 + 0.068, f"Maze {s}", fontsize=30, fontfamily="Gulzar", color=INK, ha="left", va="bottom")
    fig.add_artist(__import__("matplotlib").lines.Line2D([p.x0, axes[r][1].get_position().x1], [p.y1 + 0.06] * 2, color=INK, lw=1.4))
save(fig, os.path.join(D, "maze_AB.png"))
