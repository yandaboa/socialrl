#!/bin/bash
# LOCAL hard backstop: terminate pod ID at time AT whatever state it is in, after a last results pull that starts 12 minutes earlier.
# Usage: ID=<pod id> AT="2026-12-02 01:30:00" HOST=<ssh alias> DEST=<results dir> setsid nohup ops/kill_pod.sh > LOG 2>&1 &
ID=${ID:?pod id}; AT=${AT:?time}; here=$(dirname "$(readlink -f "$0")"); ORL=/home/yandabao/.local/bin/orl
dl=$(date -d "$AT" +%s); echo "$(date) armed: terminate $ID at $AT"
while [ $(date +%s) -lt $((dl - 720)) ]; do sleep 30; done
echo "$(date) final pull"; T=600 bash $here/rl_pull.sh ${HOST:?} ${DEST:?}
while [ $(date +%s) -lt $dl ]; do sleep 5; done
for i in 1 2 3 4 5 6; do      # org API key first (the CLI login can expire overnight); the key is never printed
  echo "$(date) terminating (try $i)"
  ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /tmp/kill_pod_out.$$ 2>&1 ) && { echo "$(date) TERMINATED (API key)"; break; }
  $ORL vms terminate $ID --yes > /tmp/kill_pod_out.$$ 2>&1 && { echo "$(date) TERMINATED"; break; }
  tail -3 /tmp/kill_pod_out.$$ | grep -vi key; sleep 30
done
