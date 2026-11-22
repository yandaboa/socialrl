#!/bin/bash
# fresh (re)start of a MARL run that has no checkpoint yet: archive the failed attempt, launch, start the watchdog
R=${1:?run}; O=/workspace/ckpt/$R; t=$(date -u +%m%d_%H%M); mkdir -p $O/failed_$t
mv $O/train.log $O/launch_*.log $O/teams $O/outputs $O/watchdog.log $O/failed_$t/ 2>/dev/null
cd /workspace/s3verl && RUN=$R bash launch_run.sh
RUN=$R FINAL=${FINAL:-400} setsid nohup bash watchdog_run.sh > $O/watchdog.log 2>&1 < /dev/null &
echo relaunched $R
