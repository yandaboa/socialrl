#!/usr/bin/env python3
"""Does the diversity a run learned go with how it does out of distribution (question 2)? One marker per maze RL run:
x = distinct successful strategies per team in the last 10 training steps (what the diversity objectives reward: distinct
exits in maze A, distinct arithmetic families among the exits in maze B), y = team success on the out-of-distribution test
(A: one exit; B: no exit behind the easy family; 192 episodes per run).   python gen_fig_diversity_ood.py
Writes fig_diversity_ood.{pdf,png} (both mazes) and fig_diversity_ood_{A,B}.{pdf,png} (one maze each). The SFT start is the checkpoint every run starts from (x = the first training step,
averaged over the runs). r = Pearson correlation over the 16 RL runs of a setting (the start is not included)."""
import os, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, "..", "figs"))
from mmstyle import new, save, legend, baseline, ARMS, INK, SEC, SETTING
from maze_data import arm_curves, RUNS, START, OOD, load, cell

RL = ["team", "mean", "poly", "div"]
XMAX = {"A": 4, "B": 3}
XLABEL = {"A": "Distinct exits per team, end of training", "B": "Distinct families per team (of 3), end of training"}


def points(s):
    pts, first = [], []
    for a in RL:
        for (_, sub, run), (_, c) in zip(RUNS[s][a], arm_curves(s, a)):
            y = c["strategies"][1]; first.append(y[0]); ood = cell(load(sub, run, OOD[s]))
            if ood is not None: pts.append((a, float(np.mean(y[-10:])), ood))
    return ("start", float(np.mean(first)), cell(load(*START[s], OOD[s]))), pts


def panel(ax, s):
    start, pts = points(s)
    for a, x, y in pts + [start]:
        _, c, m = ARMS[a]
        ax.plot([x], [y], ls="none", marker=m, markersize=6.2 if a != "start" else 7, markerfacecolor=c, markeredgecolor=INK if a == "start" else "white",
                markeredgewidth=0.6, alpha=0.92, zorder=3, clip_on=False)
    r = float(np.corrcoef([p[1] for p in pts], [p[2] for p in pts])[0, 1])
    ax.text(0.98, 0.1, f"r = {r:.2f}  ({len(pts)} runs)", transform=ax.transAxes, ha="right", fontsize=7.5, color=SEC)
    ax.set_xlim(-XMAX[s] * 0.04, XMAX[s] * 1.04); ax.set_ylim(-4, 110); ax.set_xticks(range(XMAX[s] + 1)); ax.set_yticks([0, 50, 100])
    ax.set_title(SETTING[s]); ax.set_xlabel(XLABEL[s]); baseline(ax)
    print(s, "r =", round(r, 2), "n =", len(pts), "start", [round(v, 2) for v in start[1:]])


if __name__ == "__main__":
    fig, axes = new(2, h=2.85, left=0.075, right=0.985, top=0.8, bottom=0.17, wspace=0.16)
    for ax, s in zip(axes[0], "AB"): panel(ax, s)
    axes[0][0].set_ylabel("Out-of-distribution success (%)")
    legend(fig, ["start"] + RL, line=False)
    save(fig, "diversity_ood")
    for s in "AB":       # one maze per file, same physical scale
        fig, axes = new(1, w=3.55, h=3.05, left=0.15, right=0.97, top=0.76, bottom=0.16)
        panel(axes[0][0], s); axes[0][0].set_ylabel("Out-of-distribution success (%)")
        legend(fig, ["start"] + RL, line=False, ncol=3)
        save(fig, f"diversity_ood_{s}")
