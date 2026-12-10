# Paper figures

Style: the "Modern Minimal" look of the `academic-plotting` skill (Orchestra Research, `AI-Research-SKILLs/20-ml-paper-writing/academic-plotting`), applied to data charts. The shared settings are in `mmstyle.py`. Every figure is 6.75 in wide (ICML full width); pass `w=5.5` to `new()` for NeurIPS or ICLR.

| Script | Writes | Shows |
|---|---|---|
| `gen_fig_dynamics.py` | `fig_dynamics`, `fig_dynamics_maze_A`, `fig_dynamics_maze_B`, `fig_dynamics_math` | team success, agents that succeed and distinct successful strategies per team over training |
| `gen_fig_maze_ood.py` | `fig_maze_ood`, `fig_maze_ood_A`, `fig_maze_ood_B` | held-out team success in distribution and out of distribution, maze A and B; error bars = one standard error over the four seeds |
| `gen_fig_diversity_ood.py` | `fig_diversity_ood`, `fig_diversity_ood_A`, `fig_diversity_ood_B` | per run: distinct strategies at the end of training against out-of-distribution success |
| `gen_fig_trace_math.py` | `fig_trace_math`, `fig_trace_math_short` | what the agents say: the message board of an s³ team and a polychromic team on the same MATH-500 problem at step 200, quoted from the logs (the script checks every quote against them); `_short` cuts claims to the method name |

Each script writes a PDF (for LaTeX) and a 300-dpi PNG. Run them with `~/.venvs/s3explore/bin/python`. They read `../figs/maze_data.py`, `s3_explore/seeds_report.py` and `results/`.

`fonts/` holds Inter Regular, SemiBold and their italics (SIL Open Font License 1.1, from Google Fonts), so the figures render the same on any machine.

Names in the figures follow the paper: the objectives are $s^3$, $s_{\text{avg}}$ (average success), $s_{\text{poly}}$ (polychromic) and $s_{\text{sum}}$ (sum), set as math in `mmstyle.ARMS`; maze A is "Base Exploration" and maze B is "Exploration-Math" (`mmstyle.SETTING`). File names keep `maze_A` / `_A` and `maze_B` / `_B`.
