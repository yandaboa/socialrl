#!/bin/bash
# Workstation: keep a local copy of a pod run started by run_rl_gpu.sh, until the pod stops answering (pods are deleted with their disk).
# Every 4 minutes: logs, per-step statistics and team records; every new checkpoint ckpt/step_N (bfloat16 weights, 8 GB) once it is
# complete. Usage: gpu_pull.sh HOST RUN [DEST=~/models/s3math_rl/async_dec17]     KEEP_EVERY=20: pull only steps that are multiples of it; ROOT=/workspace: the directory on the machine
H=${1:?host}; RUN=${2:?run}; D=${3:-$HOME/models/s3math_rl/async_dec17}/$RUN; O=${ROOT:-/workspace}/ckpt/$RUN; mkdir -p $D/ckpt; fails=0
while [ $fails -lt 8 ]; do
  if timeout 600 ssh -o ConnectTimeout=30 $H "cd $O && tar czf - --exclude=ckpt --exclude=io --exclude=data --exclude='serve_*.log' . 2>/dev/null" > $D/.logs.tgz 2>/dev/null && tar xzf $D/.logs.tgz -C $D 2>/dev/null; then fails=0; date +%T > $D/.last_pull
  else fails=$((fails + 1)); fi
  for s in $(timeout 60 ssh -o ConnectTimeout=30 $H "cd $O/ckpt 2>/dev/null && for d in step_*; do [ -f \$d/config.json ] && [ -n \"\$(find \$d -maxdepth 0 -mmin +2)\" ] && echo \${d#step_}; done" 2>/dev/null | sort -n); do
    [ -f $D/ckpt/step_$s/DONE ] && continue; [ $(( s % ${KEEP_EVERY:-10} )) = 0 ] || continue
    t0=$(date +%s); mkdir -p $D/ckpt/step_$s
    if timeout 3000 ssh -o ConnectTimeout=30 $H "tar cf - -C $O/ckpt step_$s" | tar xf - -C $D/ckpt && [ -f $D/ckpt/step_$s/config.json ]; then
      n=$(ssh -o ConnectTimeout=30 $H "du -sb $O/ckpt/step_$s | cut -f1"); m=$(du -sb $D/ckpt/step_$s | cut -f1)
      [ "$n" = "$m" ] && { touch $D/ckpt/step_$s/DONE; echo "$(date +%T) step_$s pulled in $(( $(date +%s) - t0 )) s ($m bytes)"; } || echo "$(date +%T) step_$s size mismatch ($n remote, $m local), will retry"
    else echo "$(date +%T) step_$s pull failed, will retry"; fi
  done
  sleep 240
done
echo "$(date +%T) stopped: $H unreachable"
