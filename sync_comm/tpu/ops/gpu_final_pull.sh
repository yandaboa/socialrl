#!/bin/bash
# Workstation: at a given time, copy the newest complete checkpoint of a pod run (whatever its step) next to the ones gpu_pull.sh
# keeps. For runs that are cut off by a pod deadline. Usage: gpu_final_pull.sh "08:03" HOST RUN [DEST=~/models/s3math_rl/async_dec17]
W=${1:?HH:MM}; H=${2:?host}; RUN=${3:?run}; D=${4:-$HOME/models/s3math_rl/async_dec17}/$RUN; O=/workspace/ckpt/$RUN; mkdir -p $D/ckpt
s=$(( $(date -d "$W" +%s) - $(date +%s) )); [ $s -gt 0 ] && sleep $s
for try in 1 2 3; do
  n=$(ssh -o ConnectTimeout=30 $H "cd $O/ckpt && for d in step_*; do [ -f \$d/config.json ] && [ -n \"\$(find \$d -maxdepth 0 -mmin +2)\" ] && echo \${d#step_}; done" 2>/dev/null | sort -n | tail -1)
  [ -z "$n" ] && { echo "$(date +%T) no checkpoint on $H"; sleep 60; continue; }
  [ -f $D/ckpt/step_$n/DONE ] && { echo "$(date +%T) newest checkpoint step_$n is already here"; exit 0; }
  t0=$(date +%s); timeout 2400 ssh -o ConnectTimeout=30 $H "tar cf - -C $O/ckpt step_$n" | tar xf - -C $D/ckpt
  a=$(ssh -o ConnectTimeout=30 $H "du -sb $O/ckpt/step_$n | cut -f1"); b=$(du -sb $D/ckpt/step_$n | cut -f1)
  [ -n "$a" ] && [ "$a" = "$b" ] && { touch $D/ckpt/step_$n/DONE; echo "$(date +%T) step_$n pulled in $(( $(date +%s) - t0 )) s"; exit 0; }
  echo "$(date +%T) step_$n incomplete ($a remote, $b local), retrying"
done
