#!/bin/bash
# Create and start a run with its watchdog. Usage: start.sh RUN STEPS "KEY=VALUE ..."   e.g. start.sh A_full_div_s1 150 "EXP=A SETTING=full OBJECTIVE=div GPUS=0 NGPU=1"
R=${1:?run}; STEPS=${2:?steps}; O=/workspace/ckpt/$R; H=$(dirname "$(readlink -f "$0")"); mkdir -p $O
[ -f $O/run.env ] || { echo "# $R: $3"; for kv in $3; do echo "export $kv"; done; echo "export STEPS=$STEPS"; } > $O/run.env
bash $H/launch.sh $R
setsid nohup bash $H/watchdog.sh $R $STEPS > $O/watchdog.log 2>&1 < /dev/null &
echo $! > $O/watchdog.pid
