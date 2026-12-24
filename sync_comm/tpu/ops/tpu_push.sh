#!/bin/bash
# Workstation: copy the code the TPU VM needs to ~/work/sync_comm on VM NAME (same file set as s3_math/ops/push.sh, plus tpu/).
# Usage: [WORKER=all|0|1] tpu_push.sh NAME      (a 16-chip VM has two hosts, workers 0 and 1; default: all of them)
N=${1:?vm name}; Z=${ZONE:-us-east1-d}; S=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd); T=$(mktemp -d)
tar czf $T/code.tgz -C $S --exclude='__pycache__' --exclude='s3_math/runs' --exclude='*.pdf' --exclude='*.png' --exclude='tpu/logs' \
  tpu s3_math async_rl verl_s3 gen_s3.py gen_sync.py gen_async.py cluster_prompts.py prompts.json
ls -la $T/code.tgz | awk '{print "code archive: " $5 " bytes"}'
gcloud compute tpus tpu-vm scp $T/code.tgz $N:~/code.tgz --zone=$Z --worker=${WORKER:-all} 2>&1 | tail -1
gcloud compute tpus tpu-vm ssh $N --zone=$Z --worker=${WORKER:-all} --command='mkdir -p ~/work/sync_comm ~/work/logs && tar xzf ~/code.tgz -C ~/work/sync_comm && echo "PUSHED $(ls ~/work/sync_comm | wc -l) entries"' 2>&1 | tail -1
rm -rf $T
