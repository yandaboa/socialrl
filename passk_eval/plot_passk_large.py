"""Unbiased pass@k (Chen et al. 2021) up to k=128 from the offline eval (128 samples/problem, T=1.0).

Usage: python plot_passk_large.py SCORES_DIR OUT_PNG
SCORES_DIR holds <model>__<set>.scores.json written by score_eval.py.
"""
import glob
import json
import os
import sys
from math import comb

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

SETS = [("math_500", "MATH-500"), ("aime25", "AIME25"), ("beyondaime", "BeyondAIME"), ("minerva", "Minerva")]
MODELS = [("base", "Qwen3-4B-Base", "#8a8984", "-", "o"),
          ("drgrpo_650", "Dr.GRPO step 650", "#eb6834", "--", "s"),
          ("polyepo_650", "Poly-EPO step 650", "#2a78d6", "--", "s"),
          ("drgrpo_850", "Dr.GRPO step 850", "#eb6834", "-", "o"),
          ("polyepo_850", "Poly-EPO step 850", "#2a78d6", "-", "o")]
SWEEP = [("base", "Qwen3-4B-Base", "#8a8984", "-", "o"),
         ("drgrpo_650", "Dr.GRPO step 650", "#f2a17e", "-", "o"),
         ("drgrpo_850", "Dr.GRPO step 850", "#eb6834", "-", "o")] + [
         (f"polyepo_{s}", f"Poly-EPO step {s}", c, "-", "o") for s, c in
         [(400, "#cde2fb"), (450, "#9ec5f4"), (500, "#6da7ec"), (650, "#3987e5"), (800, "#256abf"), (850, "#104281")]]
KS = [1, 2, 4, 8, 16, 32, 64, 128]
INK, MUTED, GRID = "#2b2b29", "#6b6a63", "#e6e5e0"


def pass_at_k(n, c, k):
    return 1.0 if n - c < k else 1.0 - comb(n - c, k) / comb(n, k)


def main():
    src, out_png = sys.argv[1], sys.argv[2]
    global MODELS
    if len(sys.argv) > 3 and sys.argv[3] == "sweep":
        MODELS = SWEEP
    table = {}
    for f in glob.glob(f"{src}/*.scores.json"):
        model, es = os.path.basename(f).replace(".scores.json", "").split("__")
        rows = json.load(open(f))
        table[(model, es)] = {k: sum(pass_at_k(r["n"], r["correct"], k) for r in rows) / len(rows) for k in KS}
    json.dump({f"{m}__{s}": v for (m, s), v in table.items()}, open(out_png.replace(".png", ".json"), "w"), indent=1)

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": INK, "axes.titlecolor": INK})
    fig, axes = plt.subplots(1, 4, figsize=(17, 4.5))
    for ax, (es, title) in zip(axes, SETS):
        for model, label, color, ls, mk in MODELS:
            if (model, es) not in table:
                continue
            ax.plot(KS, [table[(model, es)][k] for k in KS], ls=ls, marker=mk, color=color, lw=2, ms=5, label=label)
        ax.set_xscale("log", base=2)
        ax.set_xticks(KS)
        ax.set_xticklabels([str(k) for k in KS])
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_title(title, loc="left", fontsize=11)
        ax.set_xlabel("k (samples per problem)")
    axes[0].set_ylabel("pass@k")
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    title = "Poly-EPO checkpoint sweep vs Dr.GRPO: " if MODELS is SWEEP else ""
    fig.suptitle(title + "pass@k up to k=128 (unbiased estimator from 128 samples/problem, T=1.0, 4096-token cap)", x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)

    for es, title in SETS:
        print(title)
        for model, label, *_ in MODELS:
            if (model, es) in table:
                print(f"  {label:22s} " + " ".join(f"k={k}:{table[(model, es)][k]:.3f}" for k in KS))


if __name__ == "__main__":
    main()
