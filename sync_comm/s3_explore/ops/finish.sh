#!/bin/bash
# LOCAL: wait for the pod's pipeline to finish (pulling results every 10 minutes), then pull everything plus the final checkpoints,
# verify the local copy file by file (ops/verify.py), and only then terminate the pod. A separately armed hard-deadline kill
# (graph_marl/ops/kill_pod.sh) covers the case where this never completes. Usage: H=mi355x-s3x ID=<pod id> finish.sh
here=$(dirname "$(readlink -f "$0")"); H=${H:-mi355x-s3x}; export H; ORL=/home/yandabao/.local/bin/orl
D=/home/yandabao/socialrl/sync_comm/results/s3_explore; M=/home/yandabao/socialrl/sync_comm/results/s3_explore_models
term() { ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /tmp/s3x_term.$$ 2>&1 ) || $ORL vms terminate $ID --yes > /tmp/s3x_term.$$ 2>&1; }
while true; do
  bash $here/pull.sh
  timeout 40 ssh -o ConnectTimeout=20 $H "test -f /workspace/s3x/${SENT:-ALL_DONE}" && break
  sleep 600
done
echo "$(date) pipeline done: final pull"; bash $here/pull.sh; bash $here/pull_models.sh
timeout 900 ssh $H "cd /workspace/s3x && find . \( -name data -o -name base -o -name update_10 -o -name update_25 \) -prune -o -type f -print0 | xargs -0 md5sum" | python3 $here/verify.py $D $M | tail -5
if [ ${PIPESTATUS[1]} = 0 ]; then
  [ "$DRY" = 1 ] && { echo "$(date) verified (dry run: not terminating)"; exit 0; }
  term && echo "$(date) TERMINATED $ID" || echo "$(date) TERMINATE FAILED: $(tail -2 /tmp/s3x_term.$$ | grep -vi key)"
else
  echo "$(date) local copy incomplete: NOT terminating (the hard-deadline kill still will)"
fi
