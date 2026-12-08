#!/bin/bash
# LOCAL: rebuild FAIR_RESULTS.md from fair_results_head.md (hand-written), the generated tables and the figures.
cd "$(dirname "$(readlink -f "$0")")"; PY=${PY:-$HOME/.venvs/s3explore/bin/python}; RF=../results/s3_fair
$PY fair_report.py > /dev/null && mkdir -p figures && cp $RF/fig_fair_*.png figures/
{ cat fair_results_head.md; echo; for f in fig_fair_B_eval fig_fair_B_curves fig_fair_A6_eval; do [ -f figures/$f.png ] && { echo "![${f}](figures/$f.png)"; echo; }; done; echo "# Tables"; echo; cat $RF/tables_fair.md; } > FAIR_RESULTS.md
wc -l FAIR_RESULTS.md
