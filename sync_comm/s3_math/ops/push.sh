#!/bin/bash
# LOCAL: push the code the math pipeline needs to /workspace/sync_comm on a pod (tar over ssh; the pod image has no rsync).
# Usage: ops/push.sh HOST
H=${1:?host}; cd "$(dirname "$(readlink -f "$0")")/../.."
tar czf - --exclude='__pycache__' --exclude='s3_math/runs' --exclude='*.pdf' --exclude='*.png' \
  s3_math async_rl verl_s3 gen_s3.py gen_sync.py gen_async.py cluster_prompts.py prompts.json | ssh -o ConnectTimeout=30 $H 'mkdir -p /workspace/sync_comm && tar xzf - -C /workspace/sync_comm && echo PUSHED $(ls /workspace/sync_comm | wc -l)'
