"""Per-step training numbers of every maze RL run (settings A and B, four objectives, seeds 1-4), read from
results/<dir>/ckpt/<run>/teams/train_teams.jsonl (64 teams per step). Shared by the dynamics and diversity figures."""
import collections, json, os, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(D, "..", "..", "s3_explore"))
from seeds_report import RUNS, START, R, load, cell   # noqa: F401  (run list and the held-out test results)

LAST = {"A": 75, "B": 60}                             # planned length of a run, in steps
OOD = {"A": "sparse_a4000", "B": "blocked_a3000"}     # the main out-of-distribution test of each setting
ID = {"A": "dense_a2500", "B": "id_a3000"}


def strategies(rec, s):
    """the count the diversity objectives are paid for: distinct exits (A) or distinct arithmetic families among the exits (B)"""
    if s == "A": return rec["distinct_exits"]
    return len({f for f in (rec.get("families") or []) if f})      # agents that did not exit are listed as None


METRICS = {"success": lambda r, s: 100 * r["team_success"], "exited": lambda r, s: r["agents_exited"], "strategies": strategies}


def run_curves(s, sub, run):
    """metric -> (steps, values): the mean over the step's teams, for steps 1..LAST[s]"""
    f = os.path.join(R, sub, "ckpt", run, "teams", "train_teams.jsonl")
    by = collections.defaultdict(list)
    for line in open(f):
        r = json.loads(line)
        if r["step"] <= LAST[s]: by[r["step"]].append(r)
    steps = sorted(by)
    return {m: (np.array(steps), np.array([np.mean([fn(r, s) for r in by[k]]) for k in steps])) for m, fn in METRICS.items()}


def arm_curves(s, arm):
    """[(seed label, curves)] for every run of an arm"""
    return [(k, run_curves(s, sub, run)) for k, sub, run in RUNS[s][arm]]


def mean_curve(curves, metric, last):
    """mean over runs at every step 1..last. A run that stopped early keeps its last value (only A, s³, seed 3: stopped at step 50)."""
    xs = np.arange(1, last + 1); ys = []
    for c in curves:
        x, y = c[metric]; ys.append(np.interp(xs, x, y))      # np.interp holds the last value beyond the run's end
    return xs, np.mean(ys, axis=0)
