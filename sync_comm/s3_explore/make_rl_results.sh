#!/bin/bash
# LOCAL: rebuild RL_RESULTS.md from rl_results_head.md (hand-written), the generated tables and the figures.
cd "$(dirname "$(readlink -f "$0")")"; PY=${PY:-$HOME/.venvs/s3explore/bin/python}; RA=../results/s3_rl; RB=../results/s3_rl_B
$PY rl_report.py > /dev/null && mkdir -p figures && cp $RA/fig_rl_*.png $RB/fig_rl_*.png figures/ 2>/dev/null
{ cat rl_results_head.md; echo; for f in fig_rl_A_eval fig_rl_A_curves fig_rl_A6_eval fig_rl_A6_curves fig_rl_B_eval fig_rl_B_curves; do [ -f figures/$f.png ] && { echo "![${f}](figures/$f.png)"; echo; }; done; echo "# Tables"; echo; cat $RA/tables_rl.md; } > RL_RESULTS.md
wc -l RL_RESULTS.md
