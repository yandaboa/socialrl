#!/bin/bash
# On the pod: serve a model with vLLM on one GPU. Usage: ops/serve.sh MODEL_DIR NAME PORT GPU [max_model_len] ; waits until it answers.
# UTIL = share of the card (default 0.90; lower it when two servers share a card). CUDA or ROCm (MI355X), picked from the machine.
M=${1:?}; N=${2:?}; P=${3:?}; G=${4:?}; L=${5:-16384}; W=$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd); mkdir -p $W/logs      # W: the directory that holds sync_comm (/workspace on a pod)
curl -s -m 3 localhost:$P/v1/models 2>/dev/null | grep -q "\"$N\"" && { echo "already up :$P"; exit 0; }
if command -v nvidia-smi > /dev/null; then DEV="CUDA_VISIBLE_DEVICES=$G"; ATTN=""; else DEV="HIP_VISIBLE_DEVICES=$G VLLM_ROCM_USE_AITER=1"; ATTN="--attention-backend ROCM_AITER_UNIFIED_ATTN"; fi
MM=(--limit-mm-per-prompt '{"image":0,"video":0}'); [ "${TEXT_ONLY:-0}" = 1 ] && MM=()      # TEXT_ONLY=1: a text-only model (the judge)
env $DEV setsid nohup vllm serve $M --served-model-name $N --host 127.0.0.1 --port $P --dtype bfloat16 --max-model-len $L \
  --gpu-memory-utilization ${UTIL:-0.90} --max-num-seqs ${SEQS:-256} --enable-prefix-caching "${MM[@]}" $ATTN ${EXTRA_ARGS:-} > $W/logs/serve_$P.log 2>&1 < /dev/null &
for i in $(seq 120); do curl -s -m 3 localhost:$P/v1/models 2>/dev/null | grep -q "\"$N\"" && { echo "up :$P gpu $G ($N)"; exit 0; }; sleep 5; done
echo "FAILED :$P"; tail -5 $W/logs/serve_$P.log; exit 1
