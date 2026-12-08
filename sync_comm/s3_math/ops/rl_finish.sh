#!/bin/bash
# LOCAL: as soon as run RUN on HOST has logged step FINAL and saved that checkpoint, export it, pull weights and logs
# (ops/rl_rescue.sh, one retry of the pull), pull /workspace/runs, and terminate pod ID. Logs to stdout.
# Usage: ID=<pod id> HOST=b300poly RUN=name FINAL=100 DEST=~/models/s3math_rl [BASE=<HF dir on the pod>] setsid nohup ops/rl_finish.sh > LOG 2>&1 &
ID=${ID:?}; HOST=${HOST:?}; RUN=${RUN:?}; FINAL=${FINAL:?}; DEST=${DEST:?}; here=$(dirname "$(readlink -f "$0")"); ORL=/home/yandabao/.local/bin/orl
echo "$(date) waiting for $RUN to reach step $FINAL on $HOST"
while true; do
  s=$(timeout 60 ssh -o ConnectTimeout=30 $HOST "grep -c 'step:$FINAL -' /workspace/ckpt/$RUN/train.log; cat /workspace/ckpt/$RUN/ckpt/latest_checkpointed_iteration.txt" 2>/dev/null | tr '\n' ' ')
  set -- $s; [ "${1:-0}" -ge 1 ] 2>/dev/null && [ "${2:-0}" = "$FINAL" ] && break
  sleep 90
done
echo "$(date) $RUN reached step $FINAL: exporting and pulling"
for try in 1 2; do
  AT="2020-01-01 00:00:00" HOST=$HOST RUNS=$RUN DEST=$DEST BASE=${BASE:-} bash $here/rl_rescue.sh
  f=$DEST/${RUN}_step$FINAL/model.safetensors; [ -f $f ] && [ $(stat -c %s $f) -gt 8000000000 ] && { echo "$(date) weights complete"; break; }
  echo "$(date) weights incomplete after try $try"
done
T=600 bash $here/pull.sh $HOST $here/../runs/pod 2>&1 | tail -1
for i in 1 2 3 4 5 6; do
  ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /dev/null 2>&1 ) && { echo "$(date) TERMINATED $ID"; exit 0; }
  echo "$(date) terminate failed (try $i)"; sleep 30
done
