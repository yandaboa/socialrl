#!/bin/bash
# Usage: run_eval_queue.sh GPU JOBFILE   (JOBFILE lines: model_name model_path eval_set)
# Each GPU worker claims jobs from the shared list with a lock; outputs go to /root/work/passk_eval/out/.
source /root/work/env.sh
cd /root/work/run
GPU=$1; JOBS=$2; OUT=/root/work/passk_eval/out; mkdir -p $OUT
while true; do
  job=$(flock $JOBS.lock bash -c "line=\$(head -1 $JOBS); [ -n \"\$line\" ] && sed -i 1d $JOBS; echo \"\$line\"")
  [ -z "$job" ] && break
  set -- $job; name=$1; path=$2; es=$3; f=$OUT/${name}__${es}.pkl
  [ -f $f ] && continue
  for i in 1 2 3; do
    HIP_VISIBLE_DEVICES=$GPU VLLM_ROCM_USE_AITER=0 timeout 14400 python /root/work/passk_eval/gen_eval.py $path /root/work/passk_eval/prompts.json $es 128 $f > $OUT/${name}__${es}.log 2>&1
    [ -f $f ] && break
  done
  echo "$(date) gpu$GPU done $name $es $( [ -f $f ] && echo ok || echo FAILED)" >> $OUT/queue.log
done
