"""Training signals of the s3 team runs vs the Poly-EPO repro (Qwen3-4B-Base, single-agent, 128 prompts x 8).
Usage: python plot_vs_repro.py CURVES_SET.json CURVES_ACC.json OUT.png   (curves = {step: {acc, clusters, set_score, ...}})
Repro: steps 1-27 from a 27-step run of the same config (train_polyepo_4gpu.log), 201-350 from the original run, 351-850
from the no-aiter rerun.  The logs of steps 28-200 were not archived, so the repro line has a gap there."""
import glob, json, os, re, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

LOGS = os.path.expanduser("~/socialrl/node_archive/logs")
# repro: diversity/avg_of_set_avg_scores is the mean DIVERSITY of the 4-subsets (distinct clusters / 4), not the set score;
# the set score (mean correctness x diversity) is only logged as critic/returns/mean (token-weighted mean over responses).
KEYS = ["critic/score/mean", "response_length/mean", "actor/entropy", "clusters/avg_unique_clusters_across_prompts", "diversity/avg_of_set_avg_scores", "critic/returns/mean"]
def parse(paths):
    out = {}
    for p in paths:
        txt = re.sub(r"\x1b\[[0-9;]*m", "", open(p, errors="replace").read())
        for m in re.finditer(r"step:(\d+) - (.*)", txt):
            d = {}
            for k in KEYS:
                mm = re.search(re.escape(k) + r":(-?[0-9.]+)", m.group(2))
                if mm: d[k] = float(mm.group(1))
            if len(d) == len(KEYS): out[int(m.group(1))] = d
    return out
first = parse(sorted(glob.glob(f"{LOGS}/train_polyepo_qwen3_4b.restart*.log"), key=os.path.getmtime) + [f"{LOGS}/train_polyepo_qwen3_4b.log"])
rerun = parse(sorted(glob.glob(f"{LOGS}/train_polyepo_qwen3_4b_noaiter*.log"), key=os.path.getmtime))
early = parse([f"{LOGS}/train_polyepo_4gpu.log"])
repro = {s: d for s, d in first.items() if s <= 350}; repro.update(rerun)
A = {int(k): v for k, v in json.load(open(sys.argv[1])).items()}; B = {int(k): v for k, v in json.load(open(sys.argv[2])).items()}
print("repro steps", min(repro), max(repro), len(repro), "| set-score run", max(A), "| accuracy-only run", max(B))

INK, MUT, GRID, SURF = "#1f1f1e", "#6b6a63", "#e6e5df", "#fcfcfb"
C = {"repro": "#2a78d6", "set": "#eb6834", "acc": "#1baf7a"}
NAME = {"repro": "Poly-EPO repro (single agent, Qwen3-4B-Base)", "set": "s³ teams, set-score reward", "acc": "s³ teams, accuracy-only reward"}
def series(d, f):
    xs = sorted(d); return np.array(xs), np.array([f(d[x]) for x in xs])
def ma(y, w=9):
    h = w // 2; return np.array([y[max(0, i - h):i + h + 1].mean() for i in range(len(y))])   # window shrinks at the ends
PANELS = [
    ("mean correctness in training", {"repro": lambda r: r["critic/score/mean"], "set": lambda r: r["acc"], "acc": lambda r: r["acc"]}),
    ("set score: correctness × distinct clusters ÷ 4, sets of 4", {"repro": lambda r: r["critic/returns/mean"], "set": lambda r: r["set_score"], "acc": lambda r: r["set_score"]}),
    ("diversity of a set of 4: distinct clusters ÷ 4", {"repro": lambda r: r["diversity/avg_of_set_avg_scores"], "set": lambda r: r["clusters"] / 4, "acc": lambda r: r["clusters"] / 4}),
    ("response length (tokens after the prompt)", {"repro": lambda r: r["response_length/mean"], "set": lambda r: r["response_length/mean"], "acc": lambda r: r["response_length/mean"]}),
    ("policy entropy per generated token (nats)", {"repro": lambda r: r["actor/entropy"] / r["response_length/mean"], "set": lambda r: r["actor/entropy"], "acc": lambda r: r["actor/entropy"]}),
    ("messages sent per agent (ours only)", {"set": lambda r: r["sends"], "acc": lambda r: r["sends"]}),
]
plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUT, "axes.labelcolor": MUT, "xtick.color": MUT, "ytick.color": MUT, "text.color": INK, "font.family": "DejaVu Sans"})
fig, axes = plt.subplots(2, 3, figsize=(16.5, 8.6), facecolor=SURF)
axes = axes.ravel()
for ax, (title, fs) in zip(axes, PANELS):
    ax.set_facecolor(SURF); ax.grid(color=GRID, lw=0.8); ax.set_axisbelow(True)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    for key, f in fs.items():
        need = ["actor/entropy", "response_length/mean"] if key != "repro" else []
        parts = [early, repro] if key == "repro" else [{"set": A, "acc": B}[key]]
        for i, d in enumerate(parts):
            d = {st: v for st, v in d.items() if all(k in v for k in need)}
            x, y = series(d, f)
            ax.plot(x, y, color=C[key], lw=0.7, alpha=0.25)
            ax.plot(x, ma(y), color=C[key], lw=2.0, label=NAME[key] if i == 0 else None)
    if "repro" in fs:
        ax.axvspan(28, 200, color=GRID, alpha=0.45, lw=0)
        ax.text(114, 0.03, "repro logs\nnot archived", transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=8, color=MUT)
    ax.set_xlim(0, 850); ax.set_title(title, fontsize=11, loc="left", color=INK); ax.set_xlabel("training step (1,024 rollouts per step in all three)", fontsize=9)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper left", ncol=3, frameon=False, fontsize=11, bbox_to_anchor=(0.005, 0.955))
fig.suptitle("Training signals: s³ team runs vs the Poly-EPO repro   (thin = per step, thick = 9-step moving average)", x=0.012, y=0.985, ha="left", fontsize=13.5)
fig.tight_layout(rect=(0, 0, 1, 0.915)); fig.savefig(sys.argv[3], dpi=110, facecolor=SURF); print("wrote", sys.argv[3])
