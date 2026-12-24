#!/bin/bash
# LOCAL: like rl_pull.sh, but only the runs whose names match the given shell patterns (a pod that also holds other checkpoints
# under /workspace/ckpt). Copies run directories (team logs, sample transcripts, train logs; no checkpoints) and evaluation outputs.
# Usage: rl_pull_runs.sh HOST DEST_DIR "A_*_s[34] B*_s[34]"
H=${1:?host}; D=${2:?dest}; P=${3:?patterns}; mkdir -p $D
timeout ${T:-1500} ssh -o ConnectTimeout=30 $H "cd /workspace && for p in $P; do ls -d ckpt/\$p evals/\$p 2>/dev/null; done | while read d; do find \$d \( -path 'ckpt/*/ckpt' -o -path 'ckpt/*/hf' \) -prune -o -type f ! -name '*.parquet' ! -name 'serve.log' -print; done 2>/dev/null | tar c -T - 2>/dev/null | gzip -1" | tar xz -C $D 2>/dev/null \
  && echo "$(date +%H:%M) pulled $H, $(du -sh $D | cut -f1) total" || { echo "$(date +%H:%M) pull failed ($H)"; exit 1; }
