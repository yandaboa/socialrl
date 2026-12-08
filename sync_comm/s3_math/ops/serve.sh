#!/bin/bash
# On the pod: serve a model with vLLM on one GPU. Usage: ops/serve.sh MODEL_DIR NAME PORT GPU [max_model_len] ; waits until it answers.
M=${1:?}; N=${2:?}; P=${3:?}; G=${4:?}; L=${5:-16384}; mkdir -p /workspace/logs
curl -s -m 3 localhost:$P/v1/models 2>/dev/null | grep -q "\"$N\"" && { echo "already up :$P"; exit 0; }
CUDA_VISIBLE_DEVICES=$G setsid nohup vllm serve $M --served-model-name $N --host 127.0.0.1 --port $P --dtype bfloat16 --max-model-len $L \
  --gpu-memory-utilization ${UTIL:-0.90} --max-num-seqs ${SEQS:-256} --enable-prefix-caching --limit-mm-per-prompt '{"image":0,"video":0}' > /workspace/logs/serve_$P.log 2>&1 < /dev/null &
for i in $(seq 120); do curl -s -m 3 localhost:$P/v1/models 2>/dev/null | grep -q "\"$N\"" && { echo "up :$P gpu $G ($N)"; exit 0; }; sleep 5; done
echo "FAILED :$P"; tail -5 /workspace/logs/serve_$P.log; exit 1
