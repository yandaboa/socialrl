#!/bin/bash
# On the TPU VM: copy the compile caches (~/work/cache) to the bucket every 3 minutes, so that the next VM starts warm
# (a Spot VM's disk is gone when it is preempted). Usage: nohup cache_sync.sh gs://.../<name>/cache &
B=${1:?bucket prefix}; while :; do sleep 180; gcloud storage rsync -r $HOME/work/cache $B > /dev/null 2>&1 && date '+%F %T synced' ; done
