#!/bin/bash
# LOCAL: at time AT, export the latest checkpoint of every RL run on the pod as an HF directory and pull it here together with
# the runs' logs, so that the pod's termination loses nothing. BASE (optional): HF directory on the pod that supplies config and tokenizer for the export.
# Usage: AT="2026-12-06 07:30:00" HOST=rtx6k RUNS="a b" DEST=~/models/s3math_rl [BASE=/workspace/ckpt/...] setsid nohup ops/rl_rescue.sh > LOG 2>&1 &
AT=${AT:?}; HOST=${HOST:?}; RUNS=${RUNS:?}; DEST=${DEST:?}; mkdir -p $DEST
while [ $(date +%s) -lt $(date -d "$AT" +%s) ]; do sleep 30; done
for r in $RUNS; do
  for try in 1 2 3; do
    d=$(ssh -o ConnectTimeout=30 $HOST "bash /workspace/sync_comm/s3_math/ops/rl_export.sh $r ${BASE:-} 2>/workspace/logs/export_$r.log" | tail -1)
    [ -n "$d" ] && break; echo "$(date) export of $r failed (try $try)"; sleep 120
  done
  [ -n "$d" ] && ssh -o ConnectTimeout=30 $HOST "tar cf - -C $(dirname $d) $(basename $d)" | tar xf - -C $DEST && echo "$(date) pulled $d ($(du -sh $DEST/$(basename $d) | cut -f1))"
  mkdir -p $DEST/logs/$r; ssh -o ConnectTimeout=30 $HOST "cd /workspace/ckpt/$r && tar czf - teams train.log run.env watchdog.log" | tar xzf - -C $DEST/logs/$r && echo "$(date) pulled logs of $r"
done
echo "$(date) RESCUE_DONE"
