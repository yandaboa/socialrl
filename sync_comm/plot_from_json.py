"""Merge report_sync JSON tables from both machines and plot. Usage: python plot_from_json.py OUT_PNG results/*/report_*.json"""
import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from report_sync import CONDS, SETS, MODELS

out = sys.argv[1]
table = {}
for f in sys.argv[2:]:
    for k, v in json.load(open(f)).items():
        m, s, c = k.split("__")
        table[(m, s, c)] = v
models = [m for m in MODELS if any((m[0], es, c) in table for es, _ in SETS for c, *_ in CONDS)]
metrics = [("acc", "mean@1"), ("pass8", "pass@8 per team"), ("uniq", "judge clusters per team of 8"), ("setscore", "Poly-EPO set score"), ("tool", "usable tool-call rate")]
fig, axes = plt.subplots(len(SETS), len(metrics), figsize=(4.6 * len(metrics), 4.2 * len(SETS)), squeeze=False)
for r, (es, slabel) in enumerate(SETS):
    for c, (k, klabel) in enumerate(metrics):
        ax = axes[r, c]
        for mi, (model, mlabel) in enumerate(models):
            for ci, (cond, clabel, color) in enumerate(CONDS):
                v = table.get((model, es, cond))
                if v and v[k][0] == v[k][0]:
                    ax.bar(mi * 8 + ci, v[k][0], yerr=v[k][1], color=color, width=0.8, label=clabel if mi == 0 else None, capsize=1.5, error_kw={"lw": 0.8})
        ax.set_xticks([8 * i + 3 for i in range(len(models))]); ax.set_xticklabels([m[1] for m in models], fontsize=7, rotation=20, ha="right")
        ax.set_title(f"{slabel}: {klabel}", loc="left", fontsize=10)
        ax.grid(True, axis="y", color="#e6e5e0"); ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=len(CONDS), frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.0))
fig.suptitle("Zero-training communication protocols: teams of 8, T=1.0 (bars = protocol, error bars = bootstrap SE over problems)", x=0.01, ha="left", fontsize=12)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(out, dpi=150)
json.dump({"__".join(k): v for k, v in table.items()}, open(out.replace(".png", ".json"), "w"), indent=1)
print("wrote", out, len(table), "cells")
