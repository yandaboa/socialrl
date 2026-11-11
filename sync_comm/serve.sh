#!/bin/bash
# Start one vLLM OpenAI server with tool calling for the sync-comm eval.
# env: MODEL (hf id or path), NAME (served name), GPU, PORT, PARSER (hermes|qwen3_coder), UTIL, MAXLEN, EXTRA, PLATFORM (cuda|rocm)
set -e
if [ "${PLATFORM:-cuda}" = rocm ]; then
  source /root/work/env.sh; export HIP_VISIBLE_DEVICES=$GPU VLLM_ROCM_USE_AITER=0
else
  export CUDA_VISIBLE_DEVICES=$GPU VLLM_USE_FLASHINFER_SAMPLER=0 HF_HOME=/root/work/hf_cache
  [ -f /usr/local/lib/python3.12/dist-packages/nvidia/cuda_nvcc/bin/ptxas ] && export TRITON_PTXAS_PATH=/usr/local/lib/python3.12/dist-packages/nvidia/cuda_nvcc/bin/ptxas
fi
if [ "${NO_COMPILE_CFG:-0}" = 1 ]; then CC=(); else CC=(--compilation-config '{"level":0,"cudagraph_mode":"FULL"}'); fi
exec vllm serve $MODEL --served-model-name ${NAME:-m} --host 127.0.0.1 --port $PORT --dtype bfloat16 \
  --gpu-memory-utilization ${UTIL:-0.85} --max-model-len ${MAXLEN:-16384} --max-num-seqs ${MAXSEQS:-512} --max-num-batched-tokens 16384 \
  --enable-auto-tool-choice --tool-call-parser ${PARSER:-hermes} --enable-prefix-caching --seed ${SEED:-0} \
  "${CC[@]}" --disable-log-requests ${EXTRA:-}
