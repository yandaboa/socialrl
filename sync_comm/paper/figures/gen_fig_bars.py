#!/usr/bin/env python3
"""Held-out team success per method, in and out of distribution, one figure per maze setting (2 files).
python gen_fig_bars.py      Reads data/ood_<setting>.csv (written by export_data.py from the evaluation summaries: exact).

Per method: light hatched bar = in distribution, solid bar = out of distribution (the primary metric, bold label).
Bar = mean team success rate over the four seeds (192 episodes per run, each run at its last checkpoint). Error bar = one
standard error over the seeds, cut at 0 and 1. The SFT start is one checkpoint, so it has no error bar; the dotted line
separates it from the trained methods.
Tests: Base Exploration in distribution = every dead end an exit, out of distribution = one exit; Exploration-Math in
distribution = the training setting, out of distribution = no exit behind the easy arithmetic family."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from style import FIG_SINGLE, METHODS, SETTING

HERE = Path(__file__).parent
DATA = HERE / "data"
GROUP_BREAK = 0.5   # dotted separator between the SFT start and the trained methods
HANDLES = [Patch(facecolor="#6B7F8C", alpha=.35, hatch="////", edgecolor="#6B7F8C", label="In distribution"),
           Patch(facecolor="#6B7F8C", label="Out of distribution")]


def draw(ax, s, label_size=5.6):
    """the bars of one setting, with its name as the title (no y label or legend)"""
    name, tag = SETTING[s]
    rows = {r["method"]: r for r in csv.DictReader(open(DATA / f"ood_{tag}.csv"))}
    x, w = np.arange(len(METHODS)), 0.38
    for i, m in enumerate(METHODS):
        c = METHODS[m][1]; r = rows[m]
        for off, key, kw, tkw in ((-w / 2, "in", dict(alpha=0.35, edgecolor=c, lw=0.6, hatch="////"), dict(color="#555")),
                                  (+w / 2, "ood", dict(edgecolor="white", lw=0.4), dict(fontweight="bold"))):
            v = float(r[f"{key}_mean"]); se = float(r[f"{key}_se"]) if r[f"{key}_se"] else 0.0
            lo, hi = max(v - se, 0), min(v + se, 1)
            ax.bar(i + off, v, w, color=c, zorder=3, **kw)
            if se > 0:
                ax.errorbar(i + off, v, yerr=[[v - lo], [hi - v]], color="#333", lw=0.7, capsize=1.6, capthick=0.7, zorder=4)
            ax.text(i + off, hi + 0.012, f"{v:.2f}", ha="center", va="bottom", fontsize=label_size, **tkw)
    ax.axvline(GROUP_BREAK, color="#999", lw=0.6, ls=":", zorder=1)
    ax.set_xticks(x, [METHODS[m][0] for m in METHODS]); ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, 1.12); ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0]); ax.set_title(name)


if __name__ == "__main__":
    for s in SETTING:
        tag = SETTING[s][1]
        fig, ax = plt.subplots(figsize=FIG_SINGLE)
        draw(ax, s); ax.set_ylabel("Team success rate")
        ax.legend(handles=HANDLES, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, handlelength=1.2, columnspacing=0.9)
        fig.savefig(HERE / f"fig_{tag}_ood.pdf"); fig.savefig(HERE / f"fig_{tag}_ood.png"); plt.close(fig)
        print("wrote", f"fig_{tag}_ood")
