#!/usr/bin/env python3
"""Held-out team success per objective (question 2): in distribution and out of distribution, maze A and maze B.
python gen_fig_maze_ood.py     Writes fig_maze_ood.{pdf,png}.
Bars = mean of the runs (four seeds per objective), dots = single runs, 192 episodes per run. The SFT start is one checkpoint.
Tests: A in distribution = every dead end an exit, out of distribution = one exit; B in distribution = the training
setting, out of distribution = no exit behind the easy arithmetic family."""
import os, sys, statistics as st
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, "..", "figs"))
from mmstyle import new, save, legend, baseline, ARMS, INK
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
            if len(vs) > 1:      # the single runs, spread across the bar in seed order
                ax.scatter(x + np.linspace(-0.27, 0.27, len(vs)) * width, vs, s=7, color=INK, alpha=0.55, linewidths=0, zorder=3)
            ax.text(x, max(vs + [m]) + 3, f"{m:.0f}", ha="center", va="bottom", fontsize=7.5, fontweight=600, color=INK)
            if verbose: print(s, name, ARMS[arm][0], f"{m:.1f}", [round(v, 1) for v in vs])
    ax.set_xticks(range(len(TESTS))); ax.set_xticklabels([t for t, _ in TESTS], fontsize=8, color=INK)
    ax.set_xlim(-0.52, len(TESTS) - 0.48); ax.set_ylim(0, 114); ax.set_yticks([0, 50, 100]); ax.set_title(f"Maze {s}"); baseline(ax, zorder=4)


if __name__ == "__main__":
    fig, axes = new(2, h=2.75, left=0.075, right=0.99, top=0.8, bottom=0.11, wspace=0.14)
    for ax, s in zip(axes[0], "AB"): panel(ax, s, verbose=True)
    axes[0][0].set_ylabel("Team success (%)")
    legend(fig, ORDER, patch=True)
    save(fig, "maze_ood")
