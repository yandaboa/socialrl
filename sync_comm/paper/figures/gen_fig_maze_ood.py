#!/usr/bin/env python3
"""Held-out team success per objective (question 2): in distribution and out of distribution, maze A and maze B.
python gen_fig_maze_ood.py     Writes fig_maze_ood.{pdf,png} (both mazes) and fig_maze_ood_{A,B}.{pdf,png} (one maze each).
Bars = mean over the runs (four seeds per objective, 192 episodes per run). Error bars = +/- one standard error of that mean
over the seeds (sample standard deviation / sqrt(4)), cut at 0 and 100. The SFT start is one checkpoint, so it has no error bar.
Tests: A in distribution = every dead end an exit, out of distribution = one exit; B in distribution = the training
setting, out of distribution = no exit behind the easy arithmetic family."""
import os, sys, statistics as st
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, "..", "figs"))
from mmstyle import new, save, legend, baseline, ARMS, INK, SETTING
from maze_data import RUNS, START, OOD, ID, load, cell

ORDER = ["start", "team", "mean", "poly", "div"]
TESTS = [("In distribution", ID), ("Out of distribution", OOD)]


def values(s, arm, test):
    if arm == "start": return [cell(load(*START[s], test))]
    return [v for v in (cell(load(sub, run, test)) for _, sub, run in RUNS[s][arm]) if v is not None]


def panel(ax, s, verbose=False):
    n = len(ORDER); width = 0.84 / n
    for g, (name, tests) in enumerate(TESTS):
        for i, arm in enumerate(ORDER):
            vs = values(s, arm, tests[s]); m = st.mean(vs); x = g + (i - n / 2 + 0.5) * width; c = ARMS[arm][1]
            ax.bar(x, m, width * 0.86, color=c, edgecolor="white", linewidth=0.5, zorder=2)
            se = st.stdev(vs) / len(vs) ** 0.5 if len(vs) > 1 else 0.0; lo, hi = max(m - se, 0), min(m + se, 100)
            if se > 0:
                low = "white" if arm == "team" else INK; cap = width * 0.2      # the half inside a dark bar is drawn in white
                for y0, y1, col in ((m, hi, INK), (lo, m, low)):
                    ax.plot([x, x], [y0, y1], color=col, lw=0.9, zorder=3, solid_capstyle="butt")
                ax.plot([x - cap, x + cap], [hi, hi], color=INK, lw=0.9, zorder=3); ax.plot([x - cap, x + cap], [lo, lo], color=low, lw=0.9, zorder=3)
            ax.text(x, hi + 2.5, f"{m:.0f}", ha="center", va="bottom", fontsize=7.5, fontweight=600, color=INK)
            if verbose: print(s, name, ARMS[arm][0], f"mean {m:.1f}  se {se:.1f}", [round(v, 1) for v in vs])
    ax.set_xticks(range(len(TESTS))); ax.set_xticklabels([t for t, _ in TESTS], fontsize=8, color=INK)
    ax.set_xlim(-0.52, len(TESTS) - 0.48); ax.set_ylim(0, 114); ax.set_yticks([0, 50, 100]); ax.set_title(SETTING[s]); baseline(ax, zorder=4)


if __name__ == "__main__":
    fig, axes = new(2, h=2.75, left=0.075, right=0.99, top=0.8, bottom=0.11, wspace=0.14)
    for ax, s in zip(axes[0], "AB"): panel(ax, s, verbose=True)
    axes[0][0].set_ylabel("Team success (%)")
    legend(fig, ORDER, patch=True)
    save(fig, "maze_ood")
    for s in "AB":       # one maze per file, same physical scale
        fig, axes = new(1, w=3.55, h=2.95, left=0.14, right=0.98, top=0.76, bottom=0.1)
        panel(axes[0][0], s); axes[0][0].set_ylabel("Team success (%)")
        legend(fig, ORDER, patch=True, ncol=3)
        save(fig, f"maze_ood_{s}")
