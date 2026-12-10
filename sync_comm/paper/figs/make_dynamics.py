"""Training dynamics per objective (hypothesis 1): team success, agents that succeed and distinct successful strategies per team
over training, for maze A, maze B and math.   python make_dynamics.py
Writes dynamics.png (three rows) and dynamics_{maze_A,maze_B,math}.png (one row each).

Maze rows: the training batches themselves (64 teams per step, 5-step rolling mean); thin lines are the single runs (seeds 1-4),
the thick line is their mean, the number at the right is the mean at the last step.
Math row: the in-training evaluation on MATH-500 (100 teams every 10 steps), one run per objective. The polychromic run is two
runs joined at step 100 (weights only). Open circles: the same count by the stronger judge (DeepSeek) on the same evaluations.
Set SYNC_COMM to the sync_comm folder that holds results/ if the script is not run from inside it."""
import json, os, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from chic import new, save, INK, CORAL
from chic_lines import lines, legend, row_title, smooth, ARM_STYLE, S3GREY
from maze_data import arm_curves, mean_curve, LAST

ROOT = os.environ.get("SYNC_COMM", os.path.join(D, "..", ".."))
ARMS = ["team", "mean", "poly", "div"]
MAZE_PANELS = {"A": [("success", "Team success", 100, [0, 50, 100], "{:g}%", "{:.0f}"), ("exited", "Explorers that exit", 4, [0, 2, 4], "{:g}", "{:.1f}"),
                     ("strategies", "Distinct exits per team", 4, [0, 2, 4], "{:g}", "{:.1f}")],
               "B": [("success", "Team success", 100, [0, 50, 100], "{:g}%", "{:.0f}"), ("exited", "Explorers that exit", 4, [0, 2, 4], "{:g}", "{:.1f}"),
                     ("strategies", "Distinct arithmetic families per team", 3, [0, 1, 2, 3], "{:g}", "{:.1f}")]}
XT = {"A": [0, 25, 50, 75], "B": [0, 20, 40, 60]}


def maze_row(axes, s):
    data = {a: arm_curves(s, a) for a in ARMS}
    for ax, (metric, title, ymax, yt, yfmt, endfmt) in zip(axes, MAZE_PANELS[s]):
        series = []
        for a in ARMS:
            cs = [c for _, c in data[a]]
            xm, ym = mean_curve(cs, metric, LAST[s])
            series.append({"color": ARM_STYLE[a][1], "seeds": [(c[metric][0], smooth(c[metric][1])) for c in cs], "mean": (xm, smooth(ym))})
        lines(ax, series, LAST[s], ymax, title=title, xticks=XT[s], yticks=yt, yfmt=yfmt, endfmt=endfmt)


def math_rows():
    rows = json.load(open(os.path.join(ROOT, "results", "s3_math", "rl_curves", "val.json")))["rows"]
    out = {}
    for arm, key in (("Normal MARL", "team"), ("Diversity objective", "poly")):
        rs = sorted((r for r in rows if r["arm"] == arm), key=lambda r: r["step"])
        seen, keep = set(), []
        for r in rs:                      # step 100 of the polychromic arm was evaluated by both runs: the curve keeps the first
            if r["step"] not in seen: keep.append(r); seen.add(r["step"])
        out[key] = (keep, [(r["step"], r["deepseek_distinct_correct"]) for r in rs if r.get("deepseek_distinct_correct") is not None])
    return out


MATH_PANELS = [("Team success", lambda r: 100 * r["any_correct"], 100, [0, 50, 100], "{:g}%", "{:.0f}"),
               ("Agents that solve the problem", lambda r: 4 * r["agent_acc"], 4, [0, 2, 4], "{:g}", "{:.1f}"),
               ("Distinct correct approaches per team", lambda r: r["distinct_correct"], 2, [0, 1, 2], "{:g}", "{:.1f}")]


def math_row(axes):
    data = math_rows()
    for i, (ax, (title, fn, ymax, yt, yfmt, endfmt)) in enumerate(zip(axes, MATH_PANELS)):
        series = []
        for a in ("team", "poly"):
            keep, audit = data[a]
            s = {"color": ARM_STYLE[a][1], "mean": (np.array([r["step"] for r in keep]), np.array([fn(r) for r in keep]))}
            if i == 2: s["marks"] = ([x for x, _ in audit], [y for _, y in audit])
            series.append(s)
        lines(ax, series, 200, ymax, title=title, xticks=[0, 100, 200], yticks=yt, yfmt=yfmt, endfmt=endfmt)


LEG = [ARM_STYLE[a] for a in ARMS]
ROWS = [("Maze A", lambda axes: maze_row(axes, "A"), LEG, "maze_A"), ("Maze B", lambda axes: maze_row(axes, "B"), LEG, "maze_B"),
        ("Math", math_row, [ARM_STYLE["team"], ARM_STYLE["poly"]], "math")]

# all three settings on one figure
fig, axes = new(3, 3, w=5.6, h=4.9, left=0.045, right=0.985, top=0.872, bottom=0.04, hspace=1.0, wspace=0.16)
for r, (name, draw, _, _) in enumerate(ROWS):
    draw(axes[r]); row_title(fig, axes[r], name, dy=0.05)
legend(fig, LEG, axes[0][0].get_position().y1 + 0.072, x=0.47)
save(fig, os.path.join(D, "dynamics.png"))

# one row per file
for name, draw, leg, tag in ROWS:
    fig, axes = new(3, 1, w=5.6, h=4.9, left=0.045, right=0.985, top=0.74, bottom=0.13, wspace=0.16)
    draw(axes[0]); legend(fig, leg, 0.925, x=0.045)
    save(fig, os.path.join(D, f"dynamics_{tag}.png"))
