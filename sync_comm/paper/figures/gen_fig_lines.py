#!/usr/bin/env python3
"""Training dynamics, one figure per panel (9 files).   python gen_fig_lines.py
Reads data/<panel>.csv (written by export_data.py from the logs: exact values, nothing digitised).

Bold line = a method (mean over its four seeds in the maze settings, the single run in math). Faint lines of the same colour
= the single runs. Maze curves are a 5-step rolling mean and stop at the earliest checkpoint every run reached: step 50 in
Base Exploration (one s3 run stopped there; the others ran to 75) and step 60 in Exploration-Math. Math curves are the
in-training MATH-500 evaluation every 10 steps, to step 200, one run per objective; approaches are counted by the
in-training judge. Team success is a rate (0-1)."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from style import FIG_SINGLE, METHODS, SETTING

HERE = Path(__file__).parent
DATA = HERE / "data"          # one CSV per panel
ORDER = ["s3", "avg", "sum", "poly"]   # drawing order (legend order is METHODS order)

A, B = SETTING["A"], SETTING["B"]
PANELS = [  # (csv stem, title, y label, ylim or None, last step = common checkpoint, x tick step)
    (f"{A[1]}_success", f"{A[0]}: team success", "Team success rate", (0, 1.05), 50, 10),
    (f"{A[1]}_exited", f"{A[0]}: explorers that exit", "Explorers that exit (of 4)", (0, 4.2), 50, 10),
    (f"{A[1]}_strategies", f"{A[0]}: distinct exits", "Distinct exits per team", (0, 4.2), 50, 10),
    (f"{B[1]}_success", f"{B[0]}: team success", "Team success rate", (0, 1.05), 60, 20),
    (f"{B[1]}_exited", f"{B[0]}: explorers that exit", "Explorers that exit (of 4)", (0, 4.2), 60, 20),
    (f"{B[1]}_strategies", f"{B[0]}: distinct families", "Distinct families per team (of 3)", (0, 3.15), 60, 20),
    (f"{A[1]}_messages", f"{A[0]}: messages posted", "Messages posted per team", None, 50, 10),
    (f"{B[1]}_messages", f"{B[0]}: messages posted", "Messages posted per team", None, 60, 20),
    (f"{A[1]}_read", f"{A[0]}: messages read", "Messages read per team", None, 50, 10),
    (f"{B[1]}_read", f"{B[0]}: messages read", "Messages read per team", None, 60, 20),
    ("math_success", "Math: team success", "Team success rate", None, 200, 50),
    ("math_agents_solve", "Math: agents that solve it", "Agents that solve it (of 4)", None, 200, 50),
    ("math_correct_approaches", "Math: correct approaches", "Distinct correct approaches", None, 200, 50),
]


def read(stem):
    rows = list(csv.DictReader(open(DATA / f"{stem}.csv")))
    return {k: np.array([float(r[k]) if r[k] != "" else np.nan for r in rows]) for k in rows[0]}


def draw(ax, panel):
    """the curves and the x axis of one panel (no title, labels or legend); returns the legend handles and the end values"""
    stem, _, _, ylim, max_step, xtick = panel
    d = read(stem); steps = d["step"]; keep = steps <= max_step
    assert steps.max() == max_step, (stem, steps.max())
    for col in d:                                   # the single runs, faint, behind
        run, _, seed = col.partition(":")
        if seed: ax.plot(steps[keep], d[col][keep], color=METHODS[run][1], lw=0.6, alpha=0.2, zorder=2)
    handles = {}
    for run in ORDER:
        if run in d:
            label, color, _ = METHODS[run]
            handles[run], = ax.plot(steps[keep], d[run][keep], color=color, label=label, zorder=3)
    ax.set_xlim(0, max_step)
    ax.set_xticks(range(0, max_step + 1, xtick))
    if ylim:
        ax.set_ylim(*ylim)
    return [handles[m] for m in METHODS if m in handles], {m: round(float(d[m][keep][-1]), 3) for m in METHODS if m in d}


if __name__ == "__main__":
    for panel in PANELS:
        stem, title, ylabel = panel[:3]
        fig, ax = plt.subplots(figsize=FIG_SINGLE)
        handles, ends = draw(ax, panel)
        ax.set_xlabel("Training step")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.24),
                  ncol=3 if len(handles) > 4 else 2, handlelength=1.6, columnspacing=0.9)
        fig.savefig(HERE / f"fig_{stem}.pdf")
        fig.savefig(HERE / f"fig_{stem}.png")
        plt.close(fig)
        print("wrote", f"fig_{stem}", "| end values", ends)
