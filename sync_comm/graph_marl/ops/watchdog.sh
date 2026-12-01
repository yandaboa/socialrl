#!/bin/bash
# Keep a run alive until FINAL steps: relaunch from the latest checkpoint if it dies or stalls for 20 min (max 4 restarts).
# (Dec 1 2026: the pruning loop used to reuse the restart counter n, so a run that died after its first checkpoint was given up on at once.)
# NaN guard: if the trainer logs a non-finite grad norm or loss, stop the run for good (never resume from poisoned weights).
R=${1:?run}; FINAL=${2:?final step}; O=/workspace/ckpt/$R; n=0; H=$(dirname "$(readlink -f "$0")")
alive() { for p in /proc/[0-9]*; do grep -qz "^GRAPH_RUN_TAG=$R\$" $p/environ 2>/dev/null && grep -q main_ppo $p/cmdline 2>/dev/null && return 0; done; return 1; }
while true; do
  sleep 60
  # verl does not prune old checkpoints here (21 GB each): keep only the latest one
  L=$(cat $O/ckpt/latest_checkpointed_iteration.txt 2>/dev/null); [ -n "$L" ] && for d in $O/ckpt/global_step_*; do sn=${d##*_}; [ -d "$d" ] && [ "$sn" -lt "$L" ] 2>/dev/null && rm -rf "$d"; done      # only older ones: a newer directory may be mid-write
  if grep -qE "actor/(grad_norm|pg_loss):(np\.float64\()?nan" $O/train.log 2>/dev/null; then echo "$(date -u) NaN in training metrics: stopping $R for good"; bash $H/stop.sh $R; exit 2; fi
  last=$(grep -oE "step:[0-9]+ -.*timing_s/step" $O/train.log 2>/dev/null | grep -oE "^step:[0-9]+" | tail -1 | cut -d: -f2)
  age=$(( $(date +%s) - $(stat -c %Y $O/train.log 2>/dev/null || echo 0) ))
  if ! alive && [ "${last:-0}" -ge "$FINAL" ]; then echo "$(date -u) finished at $last"; exit 0; fi
  if ! alive || [ $age -gt 1200 ]; then
    [ $n -ge 4 ] && { echo "$(date -u) giving up after $n restarts"; exit 1; }
    n=$((n+1)); echo "$(date -u) run $(alive && echo stalled ${age}s || echo died) at step ${last:-?}; restart $n"; bash $H/stop.sh $R; sleep 5; bash $H/launch.sh $R; sleep 420
  fi
done
