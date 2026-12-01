#!/bin/bash
# LOCAL: every 10 minutes copy run logs and evaluation outputs from both RL pods. Usage: setsid nohup rl_sync_loop.sh > LOG 2>&1 &
here=$(dirname "$(readlink -f "$0")"); R=/home/yandabao/socialrl/sync_comm/results
while true; do
  bash $here/rl_pull.sh mi355x-s3rl $R/s3_rl 2>&1 | tail -1
  bash $here/rl_pull.sh kernel-test $R/s3_rl_B 2>&1 | tail -1
  sleep 600
done
