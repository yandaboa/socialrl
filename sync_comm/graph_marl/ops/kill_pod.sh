#!/bin/bash
# Terminate the graph-MARL pod at a fixed time (default 09:00 local on 2026-11-30), after a last data pull that starts 12 min earlier.
# The terminate happens at the deadline whether or not the pull succeeded. Usage: setsid nohup kill_pod.sh &
ID=${ID:-489c05ee-2e06-495d-b664-6b3877573e94}; AT=${AT:-"2026-11-30 09:00:00"}; here=$(dirname "$(readlink -f "$0")"); ORL=/home/yandabao/.local/bin/orl
dl=$(date -d "$AT" +%s); echo "$(date) armed: terminate $ID at $AT"
while [ $(date +%s) -lt $((dl - 720)) ]; do sleep 30; done
echo "$(date) final pull"; T=600 bash $here/pull_runs.sh
while [ $(date +%s) -lt $dl ]; do sleep 5; done
# The stored `orl` login can expire overnight (it did on Nov 30 2026: EXPIRED_SESSION at the deadline). If the first try fails, retry
# with the org API key from polyepo/.env, which does not expire with the CLI session. The key is never printed.
for i in 1 2 3 4 5 6; do
  echo "$(date) terminating (try $i)"; $ORL vms terminate $ID --yes > /tmp/kill_pod_out.$$ 2>&1 && { echo "$(date) TERMINATED"; break; }
  tail -3 /tmp/kill_pod_out.$$ | grep -vi key
  ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /tmp/kill_pod_out.$$ 2>&1 ) && { echo "$(date) TERMINATED (API key)"; break; }
  sleep 30
done
( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms get $ID 2>&1 | grep -i -m1 status ) ; echo done | sed 's/^/pods still listed with that name: /'
