#!/bin/bash
# On the pod: start an RL run (with its watchdog), wait until it finishes (or is stopped by the NaN guard / gives up), export its last
# checkpoint to a Hugging Face directory and run the held-out evaluations on the same GPU.
# Usage: rl_run_then_eval.sh RUN STEPS GPU "KEY=VALUE ..." "name:cond:depth:exits:allowance ..."
R=${1:?run}; STEPS=${2:?steps}; G=${3:?gpu}; O=/workspace/ckpt/$R; H=$(dirname "$(readlink -f "$0")"); GO=/workspace/sync_comm/graph_marl/ops
bash $GO/start.sh $R $STEPS "LAUNCHER=/workspace/sync_comm/s3_explore/run_s3x.sh $4 GPUS=$G NGPU=1"
until grep -qE "finished at|giving up|stopping .* for good" $O/watchdog.log 2>/dev/null; do sleep 60; done
bash $GO/kill.sh $R; sleep 10
S=$(cat $O/ckpt/latest_checkpointed_iteration.txt); bash $GO/export_hf.sh $R $S
bash $H/rl_eval.sh $R $O/hf/step$S $G "$5"
date -u > $O/ALL_DONE; echo "ALL_DONE $R step $S"
