#!/bin/bash
# On the LOCAL PC: copy exported HF models (ops/export_hf.sh) of the given runs to sync_comm/results/graph_marl_models/RUN/stepN and verify checksums.
# Usage: pull_models.sh RUN [RUN...]
H=${H:-mi355x-graph}; D=/home/yandabao/socialrl/sync_comm/results/graph_marl_models; mkdir -p $D
for R in "$@"; do
  mkdir -p $D/$R; t0=$(date +%s)
  timeout 3000 ssh $H "cd /workspace/ckpt/$R/hf && tar c ." | tar x -C $D/$R || { echo "$R: copy failed"; continue; }
  r=$(timeout 300 ssh $H "cd /workspace/ckpt/$R/hf && sha256sum */model.safetensors" | sort); l=$(cd $D/$R && sha256sum */model.safetensors | sort)
  [ -n "$r" ] && [ "$r" = "$l" ] && echo "$R: pulled in $(( $(date +%s) - t0 )) s, checksum OK ($(du -sh $D/$R | cut -f1))" || echo "$R: CHECKSUM MISMATCH"
done
