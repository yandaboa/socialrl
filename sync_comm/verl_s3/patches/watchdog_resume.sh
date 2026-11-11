#!/bin/bash
# relaunch the resumed s3 run from its latest checkpoint if it dies before the final step (max 5 restarts)
O=/workspace/ckpt/s3verl; FINAL=${FINAL:-260}; n=0
while [ $n -lt 5 ]; do
  sleep 120
  if ! pgrep -f "run_verl_s3[.]sh" >/dev/null && ! pgrep -f "verl[.]trainer[.]main_ppo" >/dev/null; then
    last=$(grep -oE "step:[0-9]+ -.*timing_s/step" $O/train.log | grep -oE "^step:[0-9]+" | tail -1 | cut -d: -f2)
    if [ "${last:-0}" -ge "$FINAL" ]; then echo "$(date -u) finished at $last"; exit 0; fi
    n=$((n+1)); echo "$(date -u) run died at step ${last:-?}; restart $n"; bash /workspace/s3verl/launch_resume.sh; sleep 300
  fi
done
