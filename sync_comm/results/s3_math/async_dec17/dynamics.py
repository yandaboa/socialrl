"""Training dynamics of the two Dec 17 async runs (diversity s_poly vs normal MARL s^3), from the local logs in
~/models/s3math_rl/async_dec17. Training panels use every problem rolled out in a step (16 per step, before the filter), so the two
arms are measured on the same kind of sample; lines are 10-step running means. Writes dynamics.csv and fig_dynamics.{png,pdf}.
Usage: python dynamics.py"""
import json, os, collections
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = os.path.expanduser("~/models/s3math_rl/async_dec17"); HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = {"poly": ("s3m_poly_a1", r"$s_{\mathrm{poly}}$ (diversity)", "#E69F00"), "s3": ("s3m_any_a1", r"$s^3$ (normal MARL)", "#0B5A94")}
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix", "font.size": 9,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
                     "legend.fontsize": 9, "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.2, "axes.axisbelow": True, "lines.linewidth": 1.5})

def load(run):
    steps, val = {}, {}
    for l in open(f"{D}/{run}/steps.jsonl"):
        r = json.loads(l); (steps if r["kind"] == "train" else val)[r["step"]] = r
    kept = {}
    for l in open(f"{D}/{run}/teams/oversample.jsonl"):
        r = json.loads(l); kept[r["step"]] = set(r["kept"])
    teams = {}                                       # (step, team uid) -> record; a restart can log a team twice: keep the last
    for l in open(f"{D}/{run}/teams/train_teams.jsonl"):
        r = json.loads(l); teams[(r["submit_step"], r["uid"])] = r
    by = collections.defaultdict(list)
    for (s, _), r in teams.items():
        by[s].append(r)
    rows = {}
    for s in sorted(steps):
        t = by.get(s, []); k = [r for r in t if r["problem_uid"] in kept.get(s, ())]
        if not t: continue
        m = lambda key, rs=t: float(np.mean([r[key] for r in rs]))
        rows[s] = {"step": s, "teams_rolled": len(t), "any_correct": m("any_correct"), "acc": m("acc"), "clusters": m("clusters"), "team_tokens": m("team_tokens"),
                   "score_poly": m("score_poly_len"), "score_s3": m("score_any_len"), "grad_norm": steps[s]["grad_norm"],
                   "abs_adv": float(np.mean([abs(r["team_adv"]) for r in k])) if k else np.nan, "std_adv": float(np.std([r["team_adv"] for r in k])) if k else np.nan, "teams_trained": len(k)}
    return rows, val

def smooth(x, w=10):
    x = np.asarray(x, float); return np.array([np.nanmean(x[max(0, i - w + 1): i + 1]) for i in range(len(x))])

data = {k: load(v[0]) for k, v in RUNS.items()}
data["s3"][1][0] = [json.loads(l) for l in open(f"{D}/s3m_any_a1_try1/steps.jsonl") if '"val"' in l][0]     # the baseline's step-0 evaluation is from its first start
with open(f"{HERE}/dynamics.csv", "w") as f:
    cols = ["step", "teams_rolled", "teams_trained", "any_correct", "acc", "clusters", "team_tokens", "score_poly", "score_s3", "grad_norm", "abs_adv", "std_adv"]
    f.write("arm," + ",".join(cols) + "\n")
    for k in RUNS:
        for s, r in data[k][0].items():
            f.write(k + "," + ",".join(f"{r[c]:.5g}" if isinstance(r[c], float) else str(r[c]) for c in cols) + "\n")

TRAIN = [("any_correct", "Team success (any agent correct)"), ("acc", "Agent accuracy"), ("clusters", "Distinct approaches per team"), ("team_tokens", "Tokens per team"),
         ("score_poly", r"Diversity score $s_{\mathrm{poly}}$"), ("score_s3", r"MARL score $s^3$"), ("grad_norm", "Gradient norm"), ("abs_adv", "Mean |advantage|, trained teams")]
VAL = [("polaris_heldout/any_correct", "Held-out Polaris: team success"), ("polaris_heldout/clusters", "Held-out Polaris: approaches per team")]
fig, axes = plt.subplots(2, 5, figsize=(15.5, 5.6)); axes = axes.ravel()
last_common = min(max(data[k][0]) for k in RUNS)
for ax, (key, title) in zip(axes, TRAIN):
    for k, (_, label, col) in RUNS.items():
        rows = data[k][0]; x = np.array(sorted(rows)); y = np.array([rows[s][key] for s in x])
        ax.plot(x, y, color=col, alpha=0.22, linewidth=0.7); ax.plot(x, smooth(y), color=col, label=label)
    ax.set_title(title); ax.set_xlabel("Training step"); ax.set_xlim(0, 105); ax.axvline(last_common, color="#7A8791", linewidth=0.7, linestyle=":")
for ax, (key, title) in zip(axes[8:], VAL):
    for k, (_, label, col) in RUNS.items():
        val = data[k][1]; x = sorted(val); ax.plot(x, [val[s][key] for s in x], color=col, marker="o", markersize=3.5, label=label)
    ax.set_title(title); ax.set_xlabel("Training step"); ax.set_xlim(-3, 105); ax.set_xticks(range(0, 101, 20))
h, l = axes[0].get_legend_handles_labels(); fig.legend(h, l, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.045), fontsize=11); axes[6].set_yscale("log"); axes[7].set_yscale("log")
fig.text(0.005, -0.02, f"Dec 17 async runs, one seed per arm. Training panels: all 16 problems rolled out per step (128 teams), 10-step running mean over the faint per-step values. "
         f"Dotted line: last step of the normal-MARL run ({last_common}). Held-out: 300 Polaris problems, one team each.", fontsize=8, color="#444444")
fig.tight_layout(); fig.savefig(f"{HERE}/fig_dynamics.png"); fig.savefig(f"{HERE}/fig_dynamics.pdf")
for k in RUNS:
    rows = data[k][0]; s = [x for x in sorted(rows) if x <= last_common]
    g = lambda key, lo, hi: float(np.nanmean([rows[x][key] for x in s if lo <= x <= hi]))
    print(k, "steps", min(rows), max(rows), "| steps 1-60: gnorm %.4f |adv| %.4f std adv %.4f" % (g("grad_norm", 1, 60), g("abs_adv", 1, 60), g("std_adv", 1, 60)),
          "| any 1-20 %.3f, 41-60 %.3f | acc %.3f -> %.3f | clusters %.2f -> %.2f | s_poly %.3f -> %.3f | s3 %.3f -> %.3f | tokens %.0f -> %.0f" % (
              g("any_correct", 1, 20), g("any_correct", 41, 60), g("acc", 1, 20), g("acc", 41, 60), g("clusters", 1, 20), g("clusters", 41, 60),
              g("score_poly", 1, 20), g("score_poly", 41, 60), g("score_s3", 1, 20), g("score_s3", 41, 60), g("team_tokens", 1, 20), g("team_tokens", 41, 60)))
rows = data["poly"][0]; g = lambda key, lo, hi: float(np.nanmean([rows[x][key] for x in rows if lo <= x <= hi]))
print("poly 81-100: any %.3f acc %.3f clusters %.2f s_poly %.3f s3 %.3f tokens %.0f" % tuple(g(k, 81, 100) for k in ("any_correct", "acc", "clusters", "score_poly", "score_s3", "team_tokens")))
