#!/bin/bash
# LOCAL: copy /workspace/s3x from the pod (logs, training curves, evaluation episodes and summaries; no model weights, no regenerated
# data) into sync_comm/results/s3_explore/. Usage: H=mi355x-s3x pull.sh
H=${H:-mi355x-s3x}; D=/home/yandabao/socialrl/sync_comm/results/s3_explore; mkdir -p $D
timeout ${T:-1500} ssh -o ConnectTimeout=30 $H "cd /workspace/s3x && find . \( -name 'update_*' -o -name data -o -name base \) -prune -o -type f -print | tar c -T - 2>/dev/null | gzip -1" | tar xz -C $D 2>/dev/null \
  && echo "$(date +%H:%M) pulled, $(du -sh $D | cut -f1) total" || { echo "$(date +%H:%M) pull failed"; exit 1; }
