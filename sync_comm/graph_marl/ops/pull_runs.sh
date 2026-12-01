#!/bin/bash
# Run on the LOCAL PC: copy every run directory under /workspace/ckpt on the pod (everything except checkpoints and HF model
# exports) to sync_comm/results/graph_marl/. Incremental by mtime; pass "full" to copy everything again.
H=${H:-mi355x-graph}; D=${D:-/home/yandabao/socialrl/sync_comm/results/graph_marl}; mkdir -p $D; S=$D/.last_sync
last=0; [ "$1" != full ] && [ -f $S ] && last=$(cat $S); now=$(date +%s)
timeout ${T:-1500} ssh -o ConnectTimeout=30 $H "cd /workspace/ckpt 2>/dev/null && find . \( -name ckpt -o -name hf \) -prune -o -type f -newermt @$last ! -name "*.parquet" -print | tar c -T - 2>/dev/null | gzip -1" | tar xz -C $D 2>/dev/null \
  && { echo $((now - 120)) > $S; echo "$(date -u +%F' '%H:%M) synced, $(du -sh $D | cut -f1) total"; } || { echo "$(date -u +%F' '%H:%M) sync failed"; exit 1; }
