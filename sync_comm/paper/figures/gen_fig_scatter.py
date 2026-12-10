#!/usr/bin/env python3
"""Does the diversity a run learned go with how it does out of distribution? One figure per maze setting (2 files).
python gen_fig_scatter.py     Reads data/diversity_ood_<setting>.csv (written by export_data.py from the logs: exact).

One marker per RL run: x = distinct successful strategies per team in the run's last 10 training steps (distinct exits in
Base Exploration, distinct arithmetic families among the exits in Exploration-Math), y = team success rate on the
out-of-distribution test at the run's last checkpoint (192 episodes). The SFT start is the checkpoint every run starts
from (x = the first training step, averaged over the runs). r = Pearson correlation over the 16 RL runs (start excluded)."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from style import FIG_SINGLE, METHODS, SETTING

HERE = Path(__file__).parent
DATA = HERE / "data"
XMAX = {"A": 4, "B": 3}
XLABEL = {"A": "Distinct exits per team, end of training", "B": "Distinct families per team (of 3), end of training"}
HANDLES = [Line2D([], [], ls="none", marker=mk, ms=4.5, mfc=c, mec="white", mew=0.5, label=lab) for lab, c, mk in METHODS.values()]


def draw(ax, s):
    """the points of one setting, with its name as the title and its x label (no y label or legend); returns r and n"""
    name, tag = SETTING[s]
    rows = list(csv.DictReader(open(DATA / f"diversity_ood_{tag}.csv")))
    for r in rows:
        _, c, mk = METHODS[r["method"]]
        ax.plot([float(r["strategies_end"])], [float(r["ood_success"])], ls="none", marker=mk, ms=5.5 if r["method"] == "start" else 4.5,
                mfc=c, mec="white", mew=0.5, alpha=0.9, zorder=4 if r["method"] == "start" else 3, clip_on=False)
    rl = [r for r in rows if r["method"] != "start"]
    rho = float(np.corrcoef([float(r["strategies_end"]) for r in rl], [float(r["ood_success"]) for r in rl])[0, 1])
    ax.text(0.97, 0.06, f"$r$ = {rho:.2f} ({len(rl)} runs)", transform=ax.transAxes, ha="right", fontsize=7, color="#333")
    ax.set_xlim(-0.12, XMAX[s] + 0.12); ax.set_xticks(range(XMAX[s] + 1)); ax.set_ylim(-0.04, 1.06); ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel(XLABEL[s]); ax.set_title(name)
    return rho, len(rl)


if __name__ == "__main__":
    for s in SETTING:
        tag = SETTING[s][1]
        fig, ax = plt.subplots(figsize=FIG_SINGLE)
        rho, n = draw(ax, s); ax.set_ylabel("Out-of-distribution success rate")
        ax.legend(handles=HANDLES, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=3 if len(HANDLES) > 4 else 2, handletextpad=0.2, columnspacing=0.9)
        fig.savefig(HERE / f"fig_{tag}_diversity_ood.pdf"); fig.savefig(HERE / f"fig_{tag}_diversity_ood.png"); plt.close(fig)
        print("wrote", f"fig_{tag}_diversity_ood", "| r =", round(rho, 2), "n =", n)
