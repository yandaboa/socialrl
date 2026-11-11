#!/bin/bash
# wait for checkpoint $2 of experiment $1 then kill its driver (watchdog relaunches with the new env/caps)
EXP=$1; STEP=$2; cd /root/work
while true; do
  if [ -f ckpt/$EXP/latest_checkpointed_iteration.txt ] && [ "$(cat ckpt/$EXP/latest_checkpointed_iteration.txt)" -ge "$STEP" ]; then
    sleep 60; echo "$(date) ckpt $STEP present for $EXP; killing driver for restart" >> logs/watchdog_$EXP.log
    kill $(pgrep -f "[m]ain_ppo.*experiment_name=$EXP") 2>/dev/null; exit 0
  fi
  sleep 60
done
