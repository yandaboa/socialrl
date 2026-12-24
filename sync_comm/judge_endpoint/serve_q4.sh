#!/bin/bash
# Qwen4-35B-A3B (bf16) judge in the separate ROCm 10.1 environment. env: GPU PORT
cd /workspace/judge; unset PYTHONPATH LD_LIBRARY_PATH; export HIP_VISIBLE_DEVICES=${GPU:-1} PATH=/workspace/judge/venv101/bin:$PATH TMPDIR=/workspace/judge/tmp VLLM_CACHE_ROOT=/workspace/judge/vllmcache
exec venv101/bin/vllm serve /workspace/judge/models/Qwen4-35B-A3B --served-model-name judge --host 0.0.0.0 --port ${PORT:-8202} --limit-mm-per-prompt '{"image":0,"video":0}' \
  --max-model-len 65536 --enable-prefix-caching --max-num-batched-tokens 16384 --max-num-seqs 256 --gpu-memory-utilization 0.90 --generation-config vllm ${EXTRA:-}
