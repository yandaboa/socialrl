#!/bin/bash
# On the pod: stop a run now (and the rl_run_then_eval.sh wrapper waiting on it), export its latest checkpoint and run held-out
# evaluations on the same GPU. Used to end a run early when the deadline is close.
# Usage: rl_stop_and_eval.sh RUN GPU "name:cond:depth:exits:allowance[:mathkey[:all]] ..."
R=${1:?run}; G=${2:?gpu}; O=/workspace/ckpt/$R; H=$(dirname "$(readlink -f "$0")"); GO=/workspace/sync_comm/graph_marl/ops
for p in /proc/[0-9]*; do tr '\0' ' ' < $p/cmdline 2>/dev/null | grep -q "rl_run_then_eval.sh $R " && [ "${p#/proc/}" != "$$" ] && kill ${p#/proc/} 2>/dev/null; done
bash $GO/kill.sh $R; sleep 10
S=$(cat $O/ckpt/latest_checkpointed_iteration.txt); bash $GO/export_hf.sh $R $S
bash $H/rl_eval.sh $R $O/hf/step$S $G "$3"
date -u > $O/ALL_DONE; echo "ALL_DONE $R step $S (stopped early)"
