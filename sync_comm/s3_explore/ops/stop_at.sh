#!/bin/bash
# On the pod: wait until RUN has saved the checkpoint of step STEP, then stop it there and run its held-out evaluations
# (rl_stop_and_eval.sh). Lets arms that train at different speeds be compared at the same number of steps before a deadline.
# Usage: stop_at.sh RUN GPU STEP "name:cond:depth:exits:allowance[:mathkey[:all]] ..."
R=${1:?run}; G=${2:?gpu}; N=${3:?step}; O=/workspace/ckpt/$R; H=$(dirname "$(readlink -f "$0")")
until [ "$(cat $O/ckpt/latest_checkpointed_iteration.txt 2>/dev/null || echo 0)" -ge "$N" ] && [ -f $O/ckpt/global_step_$N/actor/model_world_size_1_rank_0.pt -o -f $O/ALL_DONE ]; do sleep 20; done
[ -f $O/ALL_DONE ] && exit 0
sleep 20; bash $H/rl_stop_and_eval.sh $R $G "$4"
