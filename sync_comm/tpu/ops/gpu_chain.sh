#!/bin/bash
# On a shared machine: after the process AFTER_PID (another queue script) has ended and the run AFTER_RUN is complete, start prepared runs
# (ckpt/RUN with a run.env) one after the other on all 8 GPUs with run_rl_gpu.sh and its watchdog. A run waits until all 8 GPUs have shown
# under 1 GB for STABLE (default 10) checks one minute apart AND its disk space is free. Nothing is deleted.
# RUN:MIN_GB:1: one GPU may be in use by somebody else. The GPUs are watched for STABLE checks; one that was busy in any of them is left out
# and the run gets the other seven (three train, four serve; same batches, seed and problem order, only slower). None busy: all eight.
# Two or more busy: keep waiting. DRY=1: only say what would be started now.
# Usage: AFTER_PID=123 AFTER_RUN=name nohup bash gpu_chain.sh RUN:MIN_GB[:1] [RUN:MIN_GB[:1] ...] > ROOT/logs/gpu_chain.log 2>&1 &
#        touch ROOT/logs/gpu_chain.STOP to cancel what has not started yet
H=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); W=$(cd $H/../.. && pwd); STOPF=$W/logs/gpu_chain.STOP
say() { echo "$(date -u '+%m-%d %T')" "$@"; }
complete() { grep -q -E "^[0-9:]{8} done$" $W/ckpt/$1/train.log 2>/dev/null; }
busy() { nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits | awk -F', *' '$2 >= 1000 {printf "%s ", $1}'; }
layout() {      # RUN "BUSY GPUS": write the GPU lists into the run's run.env
  local f=$W/ckpt/$1/run.env free="" g n; for g in 0 1 2 3 4 5 6 7; do case " $2 " in *" $g "*) ;; *) free="$free $g";; esac; done; set -- $free; n=$#
  local t="$1,$2,$3"; shift 3; local p=$(echo "$@" | tr ' ' ,) u=$(for g in "$@"; do echo 0.27; done | paste -sd,) w=$(for g in "$@"; do echo 1; done | paste -sd,)
  say "layout on $n GPUs: training $t, policy servers and judges $p"; [ "${DRY:-0}" = 1 ] && return 0
  sed -i -E "s/TRAIN_GPUS=[^ ]*/TRAIN_GPUS=$t/;s/POLICY_GPUS=[^ ]*/POLICY_GPUS=$p/;s/POLICY_UTILS=[^ ]*/POLICY_UTILS=$u/;s/POLICY_WEIGHTS=[^ ]*/POLICY_WEIGHTS=$w/;s/JUDGE_GPU=[^ ]*/JUDGE_GPU=$p/" $f
}
for q in "$@"; do [ -f $W/ckpt/${q%%:*}/run.env ] || { say "${q%%:*}: no run.env"; exit 1; }; done
if [ -n "${AFTER_PID:-}" ]; then
  say "waiting for process $AFTER_PID (${AFTER_RUN:-})"
  while kill -0 $AFTER_PID 2>/dev/null; do [ -f $STOPF ] && { say "STOP file: leaving"; exit 0; }; sleep 30; done
fi
[ -z "${AFTER_RUN:-}" ] || complete $AFTER_RUN || { say "$AFTER_RUN did not complete: nothing started"; exit 1; }
for q in "$@"; do
  IFS=: read run need spare <<< "$q"; spare=${spare:-0}; complete $run && { say "$run: already complete"; continue; }
  say "$run: waiting for $((8 - $spare)) idle GPUs and $need GB of disk"; ok=0; last=""; seen=""
  while [ $ok -lt ${STABLE:-10} ]; do
    [ -f $STOPF ] && { say "STOP file: leaving"; exit 0; }
    now=$(busy); g=$(df -BG --output=avail $W | tail -1 | tr -dc 0-9); seen=$(echo $seen $now | tr ' ' '\n' | sort -un | xargs)
    if [ $(echo $seen | wc -w) -le $spare ] && [ $g -ge $need ]; then ok=$((ok + 1)); s="counting"; else ok=0; s="busy GPUs: ${seen:-none}, disk $([ $g -ge $need ] && echo ok || echo short)"; seen=""; fi
    [ "$s" = "$last" ] || say "$run: $s ($g GB free)"; last=$s; sleep ${EVERY:-60}
  done
  layout $run "$seen"; [ "${DRY:-0}" = 1 ] && continue
  RUN=$run bash $H/run_rl_gpu.sh > $W/logs/run_rl_$run.log 2>&1; say "$run: launcher exit $?: $(tail -1 $W/logs/run_rl_$run.log)"
  RUN=$run STALL=25 bash $H/ops/gpu_watchdog.sh > $W/logs/watchdog_$run.log 2>&1 || { say "$run: watchdog gave up"; bash $H/ops/gpu_stop.sh $run; exit 1; }
  say "$run: finished"
done
say "all done"
