#!/bin/bash
# On the pod: restart run RUN from its latest checkpoint if its trainer dies or its log stalls for 40 minutes before step FINAL
# (at most 5 restarts). Only touches processes of this run. Usage: RUN=name FINAL=200 setsid nohup ops/rl_watchdog.sh > LOG 2>&1 &
RUN=${RUN:?}; O=/workspace/ckpt/$RUN; FINAL=${FINAL:-200}; n=0
mine() { for pid in $(pgrep -f "$1"); do tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | grep -q -x "OUT=$O" && echo $pid; done; }
killrun() { for pid in $(ls /proc | grep -E '^[0-9]+$'); do tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | grep -q -x -E "(RAY_TMPDIR=/tmp/ray_$RUN|OUT=$O)" && kill -9 $pid 2>/dev/null; done; }
while [ $n -lt 5 ]; do
  sleep 180
  last=$(grep -oE "step:[0-9]+ -.*timing_s/step" $O/train.log 2>/dev/null | grep -oE "^step:[0-9]+" | tail -1 | cut -d: -f2)
  alive=1; [ -n "$(mine 'verl.trainer.main_ppo')" ] || alive=0
  age=$(( $(date +%s) - $(stat -c %Y $O/train.log 2>/dev/null || echo 0) ))
  if [ $alive = 0 ] && [ "${last:-0}" -ge "$FINAL" ]; then echo "$(date -u) finished at $last"; exit 0; fi
  if [ $alive = 0 ] || [ $age -gt 2400 ]; then
    n=$((n+1)); echo "$(date -u) $RUN $([ $alive = 0 ] && echo died || echo stalled ${age}s) at step ${last:-?}; restart $n"
    killrun; sleep 20; rm -rf /tmp/ray_$RUN; (cd /workspace/sync_comm/s3_math && RUN=$RUN bash ops/rl_start.sh); sleep 900
  fi
done
echo "$(date -u) giving up after $n restarts"
