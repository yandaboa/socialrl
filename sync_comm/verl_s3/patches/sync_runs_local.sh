#!/bin/bash
# Run on the LOCAL PC: every 20 min copy new/changed files of the given runs (everything except checkpoints) from a pod to
# sync_comm/results/pod_sync/<run>/, so a stopped pod can never strand results again. Exits once every run's watchdog says
# "finished" (after one last copy) or after 3 days.  Usage: setsid nohup sync_runs_local.sh HOST RUN [RUN...] &
H=$1; shift; RUNS="$*"; D=$(cd "$(dirname "$0")/../.." && pwd)/results/pod_sync; mkdir -p $D; last=0
for i in $(seq 216); do
  now=$(date +%s)
  if timeout 1500 ssh -o ConnectTimeout=30 $H "cd /workspace/ckpt && find $RUNS -path '*/ckpt' -prune -o -type f -newermt @$last -print | tar c -T - 2>/dev/null | gzip -1" | tar xz -C $D 2>/dev/null; then
    last=$((now - 120)); echo "$(date -u +%F' '%H:%M) synced $(du -sh $D | cut -f1)"
  else echo "$(date -u +%F' '%H:%M) sync failed (pod unreachable?)"; fi
  done_all=1; for r in $RUNS; do grep -q finished $D/$r/watchdog.log 2>/dev/null || done_all=0; done
  [ $done_all = 1 ] && { echo "all finished"; exit 0; }
  sleep 1200
done
