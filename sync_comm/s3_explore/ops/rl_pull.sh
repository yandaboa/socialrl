#!/bin/bash
# LOCAL: copy RL run directories (team logs, sample transcripts, train logs; no checkpoints) and evaluation outputs from a pod.
# Usage: rl_pull.sh HOST DEST_DIR      e.g. rl_pull.sh mi355x-s3rl ../results/s3_rl
H=${1:?host}; D=${2:?dest}; mkdir -p $D
timeout ${T:-1500} ssh -o ConnectTimeout=30 $H "cd /workspace && find ckpt evals \( -path 'ckpt/*/ckpt' -o -path 'ckpt/*/hf' \) -prune -o -type f ! -name '*.parquet' ! -name 'serve.log' -print 2>/dev/null | tar c -T - 2>/dev/null | gzip -1" | tar xz -C $D 2>/dev/null \
  && echo "$(date +%H:%M) pulled $H, $(du -sh $D | cut -f1) total" || { echo "$(date +%H:%M) pull failed ($H)"; exit 1; }
