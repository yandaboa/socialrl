#!/usr/bin/env python3
"""Training dynamics per objective (question 1): team success, agents that succeed and distinct successful strategies per team
over training, for maze A, maze B and math.   python gen_fig_dynamics.py
Writes fig_dynamics.{pdf,png} (three rows) and fig_dynamics_{maze_A,maze_B,math}.{pdf,png} (one row each).

Maze rows: the training batches themselves (64 teams per step, 5-step rolling mean). Thin lines are the single runs (seeds
1-4), the thick line with markers is their mean, the number at the right is the mean at the end of training.
Math row: the in-training evaluation on MATH-500 (100 teams every 10 steps), one run per objective. The polychromic run is two
runs joined at step 100 (weights only). Open markers: the same count by the stronger judge (DeepSeek) on the same evaluations.
Needs s3_explore/seeds_report.py and results/ (set PYTHONPATH and SYNC_COMM if they are not next to this checkout)."""
import json, os, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, "..", "figs"))
from mmstyle import new, save, smooth, legend, end_labels, row_label, baseline, ARMS, SEC
from maze_data import arm_curves, mean_curve, LAST

ROOT = os.environ.get("SYNC_COMM", os.path.join(D, "..", ".."))
RL = ["team", "mean", "poly", "div"]
MAZE = {"A": [("success", "Team success (%)", 100, [0, 50, 100], "{:.0f}"), ("exited", "Explorers that exit (of 4)", 4, [0, 2, 4], "{:.1f}"),
              ("strategies", "Distinct exits per team", 4, [0, 2, 4], "{:.1f}")],
        "B": [("success", "Team success (%)", 100, [0, 50, 100], "{:.0f}"), ("exited", "Explorers that exit (of 4)", 4, [0, 2, 4], "{:.1f}"),
              ("strategies", "Distinct families per team (of 3)", 3, [0, 1, 2, 3], "{:.1f}")]}
XT = {"A": [0, 25, 50, 75], "B": [0, 20, 40, 60]}


def frame(ax, xmax, ymax, xticks, yticks, title, xlabel):
    ax.set_xlim(-xmax * 0.02, xmax * 1.03); ax.set_ylim(-ymax * 0.04, ymax * 1.1)
    ax.set_xticks(xticks); ax.set_yticks(yticks); ax.set_title(title); baseline(ax)
    if xlabel: ax.set_xlabel("Training step")


def mean_line(ax, arm, x, y, every):
    _, c, m = ARMS[arm]
    ax.plot(x, y, color=c, marker=m, markevery=(every // 2, every), markersize=3.8, markeredgecolor="white", markeredgewidth=0.5, zorder=3, solid_capstyle="round")


def maze_row(axes, s, xlabel=True):
    data = {a: [c for _, c in arm_curves(s, a)] for a in RL}
    for ax, (metric, title, ymax, yt, fmt) in zip(axes, MAZE[s]):
        frame(ax, LAST[s], ymax, XT[s], yt, title, xlabel); ends = []
        for a in RL:
            for c in data[a]:
                ax.plot(c[metric][0], smooth(c[metric][1]), color=ARMS[a][1], lw=0.6, alpha=0.45, zorder=2)
            x, y = mean_curve(data[a], metric, LAST[s]); y = smooth(y)
            mean_line(ax, a, x, y, LAST[s] // 5); ends.append((float(y[-1]), ARMS[a][1]))
        end_labels(ax, ends, ymax, fmt, LAST[s] * 1.05)


def math_data():
    rows = json.load(open(os.path.join(ROOT, "results", "s3_math", "rl_curves", "val.json")))["rows"]; out = {}
    for arm, key in (("Normal MARL", "team"), ("Diversity objective", "poly")):
        rs = sorted((r for r in rows if r["arm"] == arm), key=lambda r: r["step"]); seen, keep = set(), []
        for r in rs:                      # step 100 of the polychromic arm was evaluated by both runs: the curve keeps the first
            if r["step"] not in seen: keep.append(r); seen.add(r["step"])
        out[key] = (keep, [(r["step"], r["deepseek_distinct_correct"]) for r in rs if r.get("deepseek_distinct_correct") is not None])
    return out


MATH = [("Team success (%)", lambda r: 100 * r["any_correct"], 100, [0, 50, 100], "{:.0f}"),
        ("Agents that solve it (of 4)", lambda r: 4 * r["agent_acc"], 4, [0, 2, 4], "{:.1f}"),
        ("Correct approaches per team", lambda r: r["distinct_correct"], 2, [0, 1, 2], "{:.1f}")]


def math_row(axes, xlabel=True):
    data = math_data()
    for i, (ax, (title, fn, ymax, yt, fmt)) in enumerate(zip(axes, MATH)):
        frame(ax, 200, ymax, [0, 100, 200], yt, title, xlabel); ends = []
        for a in ("team", "poly"):
            keep, audit = data[a]; x = np.array([r["step"] for r in keep]); y = np.array([fn(r) for r in keep])
            mean_line(ax, a, x, y, 4); ends.append((float(y[-1]), ARMS[a][1]))
            if i == 2:
                ax.plot([s for s, _ in audit], [v for _, v in audit], ls="none", marker=ARMS[a][2], markersize=4.2, markerfacecolor="white", markeredgecolor=ARMS[a][1],
                        markeredgewidth=1.0, zorder=4)
        end_labels(ax, ends, ymax, fmt, 200 * 1.05)
        if i == 2: ax.text(0.02, 0.07, "Open markers: stronger judge", transform=ax.transAxes, fontsize=7.5, color=SEC)


ROWS = [("Maze A", lambda axes, xl: maze_row(axes, "A", xl), RL, "maze_A"), ("Maze B", lambda axes, xl: maze_row(axes, "B", xl), RL, "maze_B"),
        ("Math", math_row, ["team", "poly"], "math")]

if __name__ == "__main__":
    # all three settings on one figure
    fig, axes = new(3, 3, h=5.9, left=0.085, right=0.955, top=0.9, bottom=0.07, wspace=0.34, hspace=0.62)
    for r, (name, draw, _, _) in enumerate(ROWS):
        draw(axes[r], r == 2); row_label(fig, axes[r][0], name)
    legend(fig, RL)
    save(fig, "dynamics")
    # one row per file
    for name, draw, arms, tag in ROWS:
        fig, axes = new(3, 1, h=2.25, left=0.05, right=0.955, top=0.76, bottom=0.17, wspace=0.34)
        draw(axes[0], True); legend(fig, arms)
        save(fig, f"dynamics_{tag}")
