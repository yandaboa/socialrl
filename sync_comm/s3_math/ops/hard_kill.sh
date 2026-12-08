#!/bin/bash
# LOCAL: terminate pod/VM ID at time AT, no questions asked (use ops/kill_pod.sh when a final results pull is wanted first).
# Usage: ID=<id> AT="2026-12-07 08:00:00" setsid nohup ops/hard_kill.sh > LOG 2>&1 &
ID=${ID:?}; AT=${AT:?}; ORL=/home/yandabao/.local/bin/orl; dl=$(date -d "$AT" +%s); echo "$(date) armed: terminate $ID at $AT"
while [ $(date +%s) -lt $dl ]; do sleep 20; done
for i in 1 2 3 4 5 6 7 8; do
  ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /dev/null 2>&1 ) && { echo "$(date) TERMINATED"; exit 0; }
  echo "$(date) terminate failed (try $i)"; sleep 30
done
