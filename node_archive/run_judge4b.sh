#!/bin/bash
source /root/work/env.sh
export HIP_VISIBLE_DEVICES=${JUDGE_GPUS:-0,1}
exec vllm serve ${JUDGE_MODEL_PATH:-Qwen/Qwen3-4B-Instruct-2507} --served-model-name judge --host 127.0.0.1 --port ${JUDGE_PORT:-8100} --dtype bfloat16 \
  --gpu-memory-utilization ${JUDGE_GPU_UTIL:-0.2} --max-model-len 40960 --max-num-seqs ${JUDGE_MAX_SEQS:-256} \
  --max-num-batched-tokens ${JUDGE_MAX_BATCHED:-65536} --enforce-eager --disable-log-requests
