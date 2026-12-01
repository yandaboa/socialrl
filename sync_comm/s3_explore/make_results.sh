#!/bin/bash
# LOCAL: rebuild RESULTS.md from results_head.md (hand-written summary), the generated tables and figures, and representative traces.
cd "$(dirname "$(readlink -f "$0")")"; R=../results/s3_explore; PY=${PY:-$HOME/.venvs/s3explore/bin/python}
$PY report.py --res $R > /dev/null && mkdir -p figures && cp $R/fig_success.png $R/fig_sft_loss.png figures/
E=$R/eval/social_sft_comm_d3/episodes.jsonl
{ cat results_head.md; echo; echo "![Team success by policy and condition](figures/fig_success.png)"; echo; echo "![SFT loss](figures/fig_sft_loss.png)"; echo; echo "# Tables"; echo; cat $R/tables.md
  echo; echo "# Traces (team SFT policy, depth 3, messaging on)"; echo; $PY traces.py $E --success-only; $PY traces.py $E --false-report; } > RESULTS.md
wc -l RESULTS.md
