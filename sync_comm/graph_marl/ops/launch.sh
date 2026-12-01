#!/bin/bash
# Start or resume a run on the pod. Usage: launch.sh RUN   (settings in /workspace/ckpt/RUN/run.env; first call starts, later calls resume)
R=${1:?run name}; O=/workspace/ckpt/$R; mkdir -p $O; . $O/run.env
VB=True; RS=disable; [ -f $O/ckpt/latest_checkpointed_iteration.txt ] && { VB=False; RS=auto; }
export GRAPH_RUN_TAG=$R RAY_TMPDIR=/tmp/ray_$R VERL_ZMQ_TAG=-$R; mkdir -p $RAY_TMPDIR      # VERL_ZMQ_TAG: unique weight-sync socket per run (verl_s3/patches/13_zmq_run_tag.py)
L=${LAUNCHER:-/workspace/sync_comm/graph_marl/run_graph.sh}      # run.env may point LAUNCHER at another trainer script (s3_explore/run_s3x.sh)
cd $(dirname $L) && OUT=$O RUN=$R RESUME=$RS VAL_BEFORE=$VB setsid nohup ./$(basename $L) > $O/launch_$(date -u +%m%d_%H%M%S).log 2>&1 < /dev/null &
echo "launched $R (resume=$RS)"
