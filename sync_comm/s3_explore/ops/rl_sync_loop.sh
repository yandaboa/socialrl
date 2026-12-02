#!/bin/bash
# LOCAL: every 10 minutes copy run logs and evaluation outputs from the RL pods.
# Usage: setsid nohup rl_sync_loop.sh ["HOST:results_subdir ..."] > LOG 2>&1 &      (default: the two Dec 1 pods)
here=$(dirname "$(readlink -f "$0")"); R=/home/yandabao/socialrl/sync_comm/results
while true; do
  for hd in ${1:-mi355x-s3rl:s3_rl kernel-test:s3_rl_B}; do bash $here/rl_pull.sh ${hd%%:*} $R/${hd##*:} 2>&1 | tail -1; done
  sleep 600
done
