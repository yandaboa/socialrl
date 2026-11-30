#!/bin/bash
# On the pod: start a run (with its watchdog), wait until it has finished, been stopped by the NaN guard or given up, then run the
# large final eval of its last checkpoint on the same GPU. Usage: run_then_eval.sh RUN STEPS GPU "KEY=VALUE ..." [N_PER_SPLIT=200]
R=${1:?run}; STEPS=${2:?steps}; G=${3:?gpu}; N=${5:-200}; O=/workspace/ckpt/$R; H=$(dirname "$(readlink -f "$0")")
bash $H/start.sh $R $STEPS "$4 GPUS=$G NGPU=1"
until grep -qE "finished at|giving up|stopping .* for good" $O/watchdog.log 2>/dev/null; do sleep 60; done
bash $H/kill.sh $R; sleep 10
mkdir -p $O/final_eval; bash $H/final_eval.sh $R $G $N > $O/final_eval/run.log 2>&1
echo "RUN_THEN_EVAL_DONE $R: $(tail -1 $O/watchdog.log | cut -c1-80)" > $O/ALL_DONE
