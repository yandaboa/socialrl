#!/bin/bash
# On the pod: keep a run started by run_rl_gpu.sh alive until it is done. If one of its processes died, or no step was logged for
# STALL minutes (default 60), everything is stopped and the run is started again from its newest resume state.
# Usage: RUN=name nohup gpu_watchdog.sh &
RUN=${RUN:?}; H=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); W=$(cd $H/../.. && pwd); O=$W/ckpt/$RUN; n=0
while sleep 60; do
  grep -q -E "^[0-9:]{8} done$" $O/train.log 2>/dev/null &&       # the loop's own last line, not text that ends in "done" (model output in a grader warning stopped a run at step 131, Dec 19)
  { echo "$(date -u +%T) $RUN done"; bash $H/ops/gpu_stop.sh $RUN; exit 0; }
  [ -f $O/STOP ] && { echo "$(date -u +%T) STOP file: leaving"; exit 0; }
  dead=0; for p in $(cat $O/pids 2>/dev/null); do kill -0 $p 2>/dev/null || dead=1; done; [ -s $O/pids ] || dead=1
  age=$(( $(date +%s) - $(stat -c %Y $O/train.log 2>/dev/null || date +%s) ))
  if [ $dead = 1 ] || [ $age -gt $(( ${STALL:-60} * 60 )) ]; then
    n=$((n + 1)); echo "$(date -u +%T) restart $n (dead=$dead, log age ${age}s)"; tail -3 $O/train.log
    [ $n -gt ${MAX_RESTARTS:-8} ] && { echo "too many restarts"; exit 1; }
    RUN=$RUN bash $H/run_rl_gpu.sh >> $W/logs/run_rl_$RUN.log 2>&1; sleep 120
  fi
done
