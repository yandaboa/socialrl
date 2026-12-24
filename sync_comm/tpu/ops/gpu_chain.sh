#!/bin/bash
# On a shared machine: after the process AFTER_PID (another queue script) has ended and the run AFTER_RUN is complete, start prepared runs
# (ckpt/RUN with a run.env) one after the other on all 8 GPUs with run_rl_gpu.sh and its watchdog. A run waits until all 8 GPUs have shown
# under 1 GB for STABLE (default 10) checks one minute apart AND its disk space is free. Nothing is deleted.
# Usage: AFTER_PID=123 AFTER_RUN=name nohup bash gpu_chain.sh RUN:MIN_GB [RUN:MIN_GB ...] > ROOT/logs/gpu_chain.log 2>&1 &
#        touch ROOT/logs/gpu_chain.STOP to cancel what has not started yet
H=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); W=$(cd $H/../.. && pwd); STOPF=$W/logs/gpu_chain.STOP
say() { echo "$(date -u '+%m-%d %T')" "$@"; }
complete() { grep -q -E "^[0-9:]{8} done$" $W/ckpt/$1/train.log 2>/dev/null; }
for q in "$@"; do [ -f $W/ckpt/${q%%:*}/run.env ] || { say "${q%%:*}: no run.env"; exit 1; }; done
if [ -n "${AFTER_PID:-}" ]; then
  say "waiting for process $AFTER_PID (${AFTER_RUN:-})"
  while kill -0 $AFTER_PID 2>/dev/null; do [ -f $STOPF ] && { say "STOP file: leaving"; exit 0; }; sleep 30; done
fi
[ -z "${AFTER_RUN:-}" ] || complete $AFTER_RUN || { say "$AFTER_RUN did not complete: nothing started"; exit 1; }
for q in "$@"; do
  run=${q%%:*}; need=${q##*:}; complete $run && { say "$run: already complete"; continue; }
  say "$run: waiting for 8 idle GPUs and $need GB of disk"; ok=0; last=""
  while [ $ok -lt ${STABLE:-10} ]; do
    [ -f $STOPF ] && { say "STOP file: leaving"; exit 0; }
    n=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '$1 < 1000' | wc -l); g=$(df -BG --output=avail $W | tail -1 | tr -dc 0-9)
    if [ "$n" = 8 ] && [ $g -ge $need ]; then ok=$((ok + 1)); s=ready; else ok=0; s="$n of 8 GPUs idle, disk $([ $g -ge $need ] && echo ok || echo short)"; fi
    [ "$s" = "$last" ] || say "$run: $s ($g GB free)"; last=$s; sleep 60
  done
  RUN=$run bash $H/run_rl_gpu.sh > $W/logs/run_rl_$run.log 2>&1; say "$run: launcher exit $?: $(tail -1 $W/logs/run_rl_$run.log)"
  RUN=$run STALL=25 bash $H/ops/gpu_watchdog.sh > $W/logs/watchdog_$run.log 2>&1 || { say "$run: watchdog gave up"; bash $H/ops/gpu_stop.sh $run; exit 1; }
  say "$run: finished"
done
say "all done"
