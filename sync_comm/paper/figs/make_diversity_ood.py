"""Does the diversity a run learned predict how it does out of distribution (hypothesis 2)? One dot per maze RL run:
x = distinct successful strategies per team in the last 10 training steps (the quantity the diversity objectives reward:
distinct exits in maze A, distinct arithmetic families among the exits in maze B), y = team success on the out-of-distribution
test (A: one exit; B: no exit behind the easy family; 192 episodes per run).   python make_diversity_ood.py
Writes maze_diversity_ood.png and maze_{A,B}_diversity_ood.png. The light grey dot is the SFT checkpoint every run starts from
(x = the first training step, averaged over the runs)."""
import os, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from chic import new, save, GREY
from chic_lines import scatter, legend, ARM_STYLE
from maze_data import arm_curves, RUNS, START, OOD, load, cell

ARMS = ["team", "mean", "poly", "div"]
XMAX = {"A": 4, "B": 3}
XLABEL = {"A": "Distinct exits per team at the end of training", "B": "Distinct arithmetic families per team at the end of training"}


def points(s, verbose=False):
    pts, first = [], []
    for a in ARMS:
        for (k, sub, run), (_, c) in zip(RUNS[s][a], arm_curves(s, a)):
            x, y = c["strategies"]; first.append(y[0])
            ood = cell(load(sub, run, OOD[s]))
            if ood is None: continue
            pts.append((float(np.mean(y[-10:])), ood, ARM_STYLE[a][1]))
            if verbose: print(s, a, run, f"strategies {pts[-1][0]:.2f}  ood {ood:.1f}")
    start = (float(np.mean(first)), cell(load(*START[s], OOD[s])), GREY)
    if verbose:
        xs, ys = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        print(s, "start", f"{start[0]:.2f} {start[1]:.1f}", "| Pearson r over the runs:", round(float(np.corrcoef(xs, ys)[0, 1]), 2), "n =", len(pts))
    return [start] + pts


LEG = [("SFT start", GREY)] + [ARM_STYLE[a] for a in ARMS]


def panel(ax, s, verbose=False):
    scatter(ax, points(s, verbose), XMAX[s], 100, title=f"Maze {s}", xticks=list(range(XMAX[s] + 1)), yticks=[0, 50, 100], yfmt="{:g}%",
            xlabel=XLABEL[s], ylabel="Out-of-distribution team success")


fig, axes = new(2, w=6.6, h=5.8, left=0.075, right=0.975, top=0.72, bottom=0.2, wspace=0.16)
for ax, s in zip(axes[0], "AB"): panel(ax, s, verbose=True)
legend(fig, LEG, 0.935, x=0.075, marker=True)
save(fig, os.path.join(D, "maze_diversity_ood.png"))
for s in "AB":
    fig, axes = new(1, w=7.4, h=5.8, left=0.13, right=0.95, top=0.72, bottom=0.2)
    scatter(axes[0][0], points(s), XMAX[s], 100, title=f"Maze {s}", xticks=list(range(XMAX[s] + 1)), yticks=[0, 50, 100], yfmt="{:g}%",
            xlabel=XLABEL[s], ylabel="Out-of-distribution team success")
    legend(fig, LEG, 0.935, x=0.13, marker=True, size=15, gap=0.22)
    save(fig, os.path.join(D, f"maze_{s}_diversity_ood.png"))
