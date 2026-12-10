#!/usr/bin/env python3
"""Write the numbers behind every figure to data/*.csv, from the logs. All values are exact (no digitising).
python export_data.py      Needs s3_explore/seeds_report.py and results/ (set PYTHONPATH and SYNC_COMM if they are not next to
this checkout). The gen_fig_*.py scripts read only data/, so the figures can be redrawn without the logs.

Line panels (one CSV per panel: step, one column per method = mean over its seeds, then method:seedK = each run):
  maze settings  the training batches (64 teams per step), 5-step centred rolling mean per run, smoothed first and then cut.
                 Cut = the earliest saved checkpoint that every run reached: Base Exploration step 50 (the s3 seed-3 run
                 stopped there; checkpoints every 25, all other runs reached 75), Exploration-Math step 60 (all runs).
  math           the in-training evaluation on MATH-500 (100 teams every 10 steps), one run per objective, steps 0-200, not
                 smoothed. s_poly is two runs joined at step 100 (the first run's step-100 evaluation is kept). Approaches
                 are counted by the in-training judge (Qwen3-4B-Instruct).
Bars   ood_<setting>.csv: held-out team success rate per method, in and out of distribution: mean over the seeds and one
       standard error (sample standard deviation / sqrt(n)); the SFT start is one checkpoint (no standard error).
       Each run is evaluated at its own last checkpoint (192 episodes).
Points diversity_ood_<setting>.csv: per run, distinct successful strategies per team in its last 10 training steps and its
       out-of-distribution success rate; the SFT start uses the first training step, averaged over the runs."""
import csv, json, os, sys, statistics as st
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(D, "..", "figs"))
from maze_data import RUNS, START, OOD, ID, LAST, R, METRICS, arm_curves, load, cell
METRICS["messages"] = lambda r, s: r["messages"]            # messages posted to the board per team
METRICS["read"] = lambda r, s: r["n_read_messages"]         # messages read per team
from style import SETTING

ROOT = os.environ.get("SYNC_COMM", os.path.join(D, "..", ".."))
OUT = os.path.join(D, "data"); os.makedirs(OUT, exist_ok=True)
ARM = {"team": "s3", "mean": "avg", "poly": "poly", "div": "sum"}      # name in the logs -> name in the paper
SAVE_FREQ = {"A": 25, "B": 20}                                         # steps between saved checkpoints (run.env)
SCALE = {"success": 0.01, "exited": 1.0, "strategies": 1.0, "messages": 1.0, "read": 1.0}            # success is logged in percent: write a rate


def smooth(y, k=5):
    """centred rolling mean, window k, shrinking at the ends"""
    y = np.asarray(y, float); h = k // 2
    return np.array([y[max(0, i - h): i + h + 1].mean() for i in range(len(y))])


def write(name, header, rows):
    with open(os.path.join(OUT, name + ".csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)
    print("wrote data/" + name + ".csv", len(rows), "rows")


def num(v): return "" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.4f}"


for s in "AB":
    tag = SETTING[s][1]; curves = {a: arm_curves(s, a) for a in ARM}
    last = {(a, k): int(c["success"][0].max()) for a in ARM for k, c in curves[a]}
    cut = min(min(last.values()), LAST[s]) // SAVE_FREQ[s] * SAVE_FREQ[s]
    print(SETTING[s][0], "cut at step", cut, "| runs that ended before the planned", LAST[s], ":", {k: v for k, v in last.items() if v < LAST[s]})
    steps = np.arange(1, cut + 1)
    for metric in ("success", "exited", "strategies", "messages", "read"):
        cols = {}
        for a, name in ARM.items():
            per = []
            for k, c in curves[a]:
                x, y = c[metric]; assert x.max() >= cut, (a, k)
                per.append((k, np.interp(steps, x, smooth(y) * SCALE[metric])))
            cols[name] = np.mean([y for _, y in per], axis=0)
            for k, y in per: cols[f"{name}:seed{k}"] = y
        order = [n for n in ARM.values()] + [c for c in cols if ":" in c]
        write(f"{tag}_{metric}", ["step"] + order, [[int(t)] + [num(float(cols[c][i])) for c in order] for i, t in enumerate(steps)])

    # held-out success, in and out of distribution
    rows = []
    for a, name in [("start", "start")] + list(ARM.items()):
        row = [name]
        for test in (ID[s], OOD[s]):
            vs = [cell(load(*START[s], test))] if a == "start" else [v for v in (cell(load(sub, run, test)) for _, sub, run in RUNS[s][a]) if v is not None]
            vs = [v / 100 for v in vs]
            row += [num(st.mean(vs)), num(st.stdev(vs) / len(vs) ** 0.5 if len(vs) > 1 else None), len(vs)]
        rows.append(row)
    write(f"ood_{tag}", ["method", "in_mean", "in_se", "in_n", "ood_mean", "ood_se", "ood_n"], rows)

    # diversity at the end of training against out-of-distribution success, one row per run
    rows, first = [], []
    for a, name in ARM.items():
        for (k, sub, run), (_, c) in zip(RUNS[s][a], curves[a]):
            y = c["strategies"][1]; first.append(y[0]); ood = cell(load(sub, run, OOD[s]))
            if ood is not None: rows.append([name, k, num(float(np.mean(y[-10:]))), num(ood / 100)])
    rows.append(["start", "", num(float(np.mean(first))), num(cell(load(*START[s], OOD[s])) / 100)])
    write(f"diversity_ood_{tag}", ["method", "seed", "strategies_end", "ood_success"], rows)

# math: the in-training evaluation
val = json.load(open(os.path.join(ROOT, "results", "s3_math", "rl_curves", "val.json")))["rows"]; runs = {}
for arm, name in (("Normal MARL", "s3"), ("Diversity objective", "poly")):
    keep = {}
    for r in sorted((r for r in val if r["arm"] == arm), key=lambda r: r["step"]): keep.setdefault(r["step"], r)
    runs[name] = keep
steps = sorted(set(runs["s3"]) & set(runs["poly"])); print("Math steps", steps[0], "to", steps[-1], "| last step per run", {n: max(v) for n, v in runs.items()})
for metric, fn in (("success", lambda r: r["any_correct"]), ("agents_solve", lambda r: 4 * r["agent_acc"]), ("correct_approaches", lambda r: r["distinct_correct"])):
    write(f"math_{metric}", ["step", "s3", "poly"], [[t, num(float(fn(runs["s3"][t]))), num(float(fn(runs["poly"][t])))] for t in steps])
