#!/bin/bash
# On the pod: serve MODEL on GPU with vLLM (default attention backend; see graph_marl/README.md for why) and wait until it answers.
# Usage: serve.sh MODEL_DIR GPU   -> port 8300 + GPU, log /workspace/s3x/serve_gpuGPU.log, pid in /workspace/s3x/serve_gpuGPU.pid
M=${1:?model}; G=${2:?gpu}; P=$((8300 + G)); L=/workspace/s3x/serve_gpu$G
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
[ -f $L.pid ] && kill $(cat $L.pid) 2>/dev/null && sleep 8
HIP_VISIBLE_DEVICES=$G setsid nohup vllm serve $M --served-model-name m --host 127.0.0.1 --port $P --dtype bfloat16 --max-model-len 32768 --max-num-seqs ${MAX_SEQS:-256} \
  --gpu-memory-utilization ${UTIL:-0.9} --enable-prefix-caching --generation-config vllm > $L.log 2>&1 < /dev/null &
echo $! > $L.pid
for i in $(seq 200); do curl -s -m 2 localhost:$P/v1/models > /dev/null && { echo "serving $M on GPU $G port $P"; exit 0; }; kill -0 $(cat $L.pid) 2>/dev/null || break; sleep 3; done
echo "SERVE_FAILED $M (see $L.log)"; exit 1
