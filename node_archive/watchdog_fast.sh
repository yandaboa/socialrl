#!/bin/bash
# Usage: watchdog.sh EXP  (relaunch env must be exported by caller: GPUS NGPUS ALGO ... ). Relaunches run_train.sh when the
# driver dies before TOTAL_STEPS; verl resume_mode=auto resumes from the latest checkpoint in /root/work/ckpt/$EXP.
EXP=$1; MAXR=${MAXR:-20}; n=0
cd /root/work
while true; do
  while pgrep -f "[m]ain_ppo.*experiment_name=${EXP} " >/dev/null || pgrep -f "[m]ain_ppo.*experiment_name=${EXP}$" >/dev/null; do sleep 60; done
  sleep 20
  if grep -q "step:${TOTAL_STEPS} " logs/train_${EXP}.log 2>/dev/null; then echo "$(date) $EXP reached TOTAL_STEPS; watchdog exit" >> logs/watchdog_${EXP}.log; exit 0; fi
  n=$((n+1)); if [ $n -gt $MAXR ]; then echo "$(date) $EXP too many restarts" >> logs/watchdog_${EXP}.log; exit 1; fi
  # clean leftover ray processes of this experiment
  for p in $(pgrep -f "ray_${EXP}"); do kill $(pstree -p $p | grep -o "([0-9]*)" | tr -d "()") 2>/dev/null; done; sleep 10
  cp logs/train_${EXP}.log logs/train_${EXP}.restart${n}.log 2>/dev/null
  echo "$(date) relaunching $EXP (restart $n)" >> logs/watchdog_${EXP}.log
  EXP=$EXP VAL_BEFORE=False nohup ${TRAIN_SCRIPT:-./run_train.sh} > logs/${EXP}_outer.log 2>&1 &
  sleep 300
done
