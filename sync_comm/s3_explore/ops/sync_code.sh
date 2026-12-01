#!/bin/bash
# LOCAL: copy the code a pod needs for RL (s3_explore, graph_marl ops, verl patches) to /workspace/sync_comm. Usage: sync_code.sh HOST
cd /home/yandabao/socialrl/sync_comm && tar c --exclude=__pycache__ --exclude='s3_explore/data/demos/*.jsonl' --exclude=s3_explore/data/manifests --exclude=s3_explore/figures async_rl verl_s3 graph_marl s3_explore cluster_prompts.py gen_s3.py gen_sync.py gen_async.py 2>/dev/null | gzip -1 | timeout 600 ssh ${1:?host} 'mkdir -p /workspace/sync_comm && cd /workspace/sync_comm && tar xz && echo synced'
