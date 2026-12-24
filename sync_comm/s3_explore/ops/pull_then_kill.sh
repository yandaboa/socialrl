#!/bin/bash
# LOCAL hard backstop: at AT minus 12 minutes pull the matching runs from the pod (rl_pull_runs.sh; EXTRA: more paths under
# /workspace to copy as they are), then terminate pod ID at AT whatever state it is in.
# Usage: ID=<pod id> AT="2026-12-09 08:50:00" HOST=<ssh alias> DEST=<results dir> PAT="A_*_s[34] B*_s[34]" [EXTRA="runs/passk"] [EXTRA_DEST=dir] setsid nohup ops/pull_then_kill.sh > LOG 2>&1 &
ID=${ID:?pod id}; AT=${AT:?time}; here=$(dirname "$(readlink -f "$0")"); ORL=/home/yandabao/.local/bin/orl
dl=$(date -d "$AT" +%s); echo "$(date) armed: terminate $ID at $AT"
while [ $(date +%s) -lt $((dl - 720)) ]; do sleep 30; done
echo "$(date) final pull"; T=480 bash $here/rl_pull_runs.sh ${HOST:?} ${DEST:?} "${PAT:?}"
[ -n "${EXTRA:-}" ] && { mkdir -p ${EXTRA_DEST:?}; timeout 150 ssh -o ConnectTimeout=30 $HOST "cd /workspace && tar czf - $EXTRA" | tar xzf - -C $EXTRA_DEST && echo "$(date) pulled $EXTRA"; }
while [ $(date +%s) -lt $dl ]; do sleep 5; done
for i in 1 2 3 4 5 6 7 8; do      # the key is never printed
  ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /dev/null 2>&1 ) && { echo "$(date) TERMINATED"; exit 0; }
  echo "$(date) terminate failed (try $i)"; sleep 30
done
