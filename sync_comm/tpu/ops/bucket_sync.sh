#!/bin/bash
# On the TPU VM, after a saved checkpoint (loop.py --after-save): copy the run to the bucket so that a preempted Spot VM loses at
# most the steps since the last save. Usage: bucket_sync.sh RUN_DIR BUCKET_PREFIX   (e.g. ~/work/runs/poly1 gs://.../yanda/runs/poly1)
# Logs and step_N weights are synced as they are. The resume state (50 GB for the 4B model) is uploaded as resume_step_N and
# marked COMPLETE when it is all there; older resume states in the bucket are then deleted. run_rl.sh resumes from the newest
# COMPLETE one.
O=${1:?run dir}; B=${2:?bucket prefix}
gcloud storage rsync -r $O $B -x '^(io/|ckpt/resume_step_).*' > /dev/null 2>&1
r=$(ls -d $O/ckpt/resume_step_* 2>/dev/null | grep -v '\.tmp$' | awk -F_ '{print $NF, $0}' | sort -n | tail -1 | cut -d' ' -f2); [ -z "$r" ] && exit 0
n=$(basename $r)
gcloud storage rsync -r $r $B/ckpt/$n > /dev/null 2>&1 && echo ok | gcloud storage cp - $B/ckpt/$n/COMPLETE > /dev/null 2>&1 || { echo "bucket sync of $n failed"; exit 1; }
for old in $(gcloud storage ls $B/ckpt/ 2>/dev/null | grep -o 'resume_step_[0-9]*' | sort -u); do [ "$old" != "$n" ] && gcloud storage rm -r $B/ckpt/$old > /dev/null 2>&1; done
echo "$(date '+%F %T') synced $n to $B"
