# Paper figures

Style: the guide at `/home/yandabao/socialrl/style.MD` (ICML-style, one image per panel). Its rcParams and sizes are in `style.py`, with this paper's method names and colours: SFT start grey, $s^3$ blue, $s_{\text{avg}}$ teal, $s_{\text{poly}}$ orange, $s_{\text{sum}}$ red, the same in every figure. Maze A is "Base Exploration" and maze B is "Exploration-Math".

| Script | Writes | Shows |
|---|---|---|
| `export_data.py` | `data/*.csv` | the numbers behind every chart, read from the logs (exact, nothing digitised) |
| `gen_fig_lines.py` | `fig_base_exploration_{success,exited,strategies,messages,read}`, `fig_exploration_math_{success,exited,strategies,messages,read}`, `fig_math_{success,agents_solve,correct_approaches}` | training dynamics, one panel per file; `messages` = messages posted to the board per team, `read` = messages read per team (`messages` and `n_read_messages` in the training records) |
| `gen_fig_bars.py` | `fig_base_exploration_ood`, `fig_exploration_math_ood` | held-out team success per method, in distribution (light, hatched) and out of distribution (solid); error bars = one standard error over the four seeds |
| `gen_fig_scatter.py` | `fig_base_exploration_diversity_ood`, `fig_exploration_math_diversity_ood` | per run: distinct strategies at the end of training against out-of-distribution success |
| `gen_fig_combined.py` | `fig_dynamics`, `fig_maze_ood`, `fig_diversity_ood` | the same panels as multi-panel figures at full width (6.75 in): 3 x 3 dynamics, both bar charts, both scatters |
| `gen_fig_trace_math.py` | `fig_trace_math`, `fig_trace_math_short` | what the agents say: the message board of an $s^3$ team and an $s_{\text{poly}}$ team on the same MATH-500 problem at step 200, quoted from the logs (the script checks every quote against them); `_short` cuts claims to the method name |

Each script writes a PDF (for LaTeX) and a 300-dpi PNG. Charts are 3.25 in wide (ICML single column); the trace is 6.75 in (full width).

To regenerate: `python export_data.py` (needs `PYTHONPATH=<checkout>/sync_comm/s3_explore` and the `results/` folder), then the three chart scripts, which read only `data/`. Use `~/.venvs/s3explore/bin/python`. The trace script reads `~/models/s3math_rl/logs`.

Cut-off of the training curves (the guide's rule: the earliest checkpoint every run reached):
- Base Exploration: step 50. One $s^3$ run (seed 3) stopped at step 50; every other run reached step 75. Checkpoints are saved every 25 steps.
- Exploration-Math: step 60 (all runs).
- Math: step 200 (both runs).

The bars and the scatter use each run's own last checkpoint, so in Base Exploration they are from step 75 for every run except that one.

`modern_minimal/` holds the three multi-panel PNGs in the earlier Modern Minimal style (Base Exploration to step 75, success in percent), copied from commit `937e629`; the scripts that made them (`mmstyle.py` and the old `gen_fig_*.py`) are in the git history at that commit.
