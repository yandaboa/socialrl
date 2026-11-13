#!/bin/bash
# relaunch the s3team run from its latest checkpoint if it dies or its log stalls for 30 min before the final step (max 6 restarts)
O=/workspace/ckpt/${RUN:?set RUN}; FINAL=${FINAL:-400}; n=0
while [ $n -lt 6 ]; do
  sleep 120
  last=$(grep -oE "step:[0-9]+ -.*timing_s/step" $O/train.log | grep -oE "^step:[0-9]+" | tail -1 | cut -d: -f2)
  alive=1; pgrep -f "verl[.]trainer[.]main_ppo" >/dev/null || alive=0
  age=$(( $(date +%s) - $(stat -c %Y $O/train.log) ))
  if [ $alive = 0 ] && [ "${last:-0}" -ge "$FINAL" ]; then echo "$(date -u) finished at $last"; exit 0; fi
  if [ $alive = 0 ] || [ $age -gt 1800 ]; then
    n=$((n+1)); echo "$(date -u) run $([ $alive = 0 ] && echo died || echo stalled ${age}s) at step ${last:-?}; restart $n"; RUN=$RUN bash /workspace/s3verl/launch_run.sh; sleep 600
  fi
done
echo "$(date -u) giving up after $n restarts"
