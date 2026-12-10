#!/usr/bin/env python3
"""The three multi-panel figures, in the same style and from the same data as the one-panel files:
  fig_dynamics       3 x 3: team success, agents that succeed and distinct strategies over training; rows = Base Exploration,
                     Exploration-Math, Math
  fig_maze_ood       held-out team success in and out of distribution, both maze settings
  fig_diversity_ood  distinct strategies at the end of training against out-of-distribution success, both maze settings
python gen_fig_combined.py      Reads data/*.csv. Full ICML width (6.75 in). See gen_fig_lines.py, gen_fig_bars.py and
gen_fig_scatter.py for what each panel shows; curves stop at the common checkpoint (Base Exploration: step 50)."""
from pathlib import Path
import matplotlib.pyplot as plt
import gen_fig_lines as L
import gen_fig_bars as B
import gen_fig_scatter as S
from style import SETTING

HERE = Path(__file__).parent
W = 6.75


def save(fig, name):
    fig.savefig(HERE / f"fig_{name}.pdf"); fig.savefig(HERE / f"fig_{name}.png"); plt.close(fig); print("wrote", f"fig_{name}")


# training dynamics: one row per setting, the y label of a panel is its title
fig, axes = plt.subplots(3, 3, figsize=(W, 5.6))
rows = [SETTING["A"][0], SETTING["B"][0], "Math"]
GRID = [p for p in L.PANELS if not p[0].endswith(("_messages", "_read"))]
for k, panel in enumerate(GRID):
    ax = axes[k // 3][k % 3]
    handles, _ = L.draw(ax, panel)
    ax.set_title(panel[2], fontsize=8.5)
    if k % 3 == 0: ax.set_ylabel(rows[k // 3], fontweight="bold", fontsize=9.5, labelpad=6)
    if k // 3 == 2: ax.set_xlabel("Training step")
    if k == 0: legend = handles
fig.tight_layout(w_pad=1.2, h_pad=1.2)
fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=4, handlelength=1.8, columnspacing=1.8, fontsize=10)
save(fig, "dynamics")

# held-out success, both maze settings
fig, axes = plt.subplots(1, 2, figsize=(W, 2.5))
for ax, s in zip(axes, SETTING): B.draw(ax, s, label_size=6)
axes[0].set_ylabel("Team success rate")
fig.tight_layout(w_pad=1.5)
fig.legend(handles=B.HANDLES, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=2, handlelength=1.2, columnspacing=1.8, fontsize=10)
save(fig, "maze_ood")

# diversity against out-of-distribution success, both maze settings
fig, axes = plt.subplots(1, 2, figsize=(W, 2.6))
for ax, s in zip(axes, SETTING): S.draw(ax, s)
axes[0].set_ylabel("Out-of-distribution success rate")
fig.tight_layout(w_pad=1.5)
fig.legend(handles=S.HANDLES, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=5, handletextpad=0.2, columnspacing=1.8, fontsize=10)
save(fig, "diversity_ood")
