#!/bin/bash
# Local LLM judge for Poly-EPO clustering (replaces the Gemini endpoint). OpenAI-compatible server on :8100.
source /root/work/env.sh
export HIP_VISIBLE_DEVICES=${JUDGE_GPU:-0}
JUDGE_MODEL_PATH=${JUDGE_MODEL_PATH:-Qwen/Qwen3-8B}
exec vllm serve "$JUDGE_MODEL_PATH" \
  --served-model-name judge \
  --host 127.0.0.1 --port 8100 \
  --dtype bfloat16 \
  --gpu-memory-utilization ${JUDGE_GPU_UTIL:-0.18} \
  --max-model-len ${JUDGE_MAX_LEN:-40960} \
  --max-num-seqs ${JUDGE_MAX_SEQS:-128} \
  --max-num-batched-tokens ${JUDGE_MAX_BATCHED:-32768} \
  --disable-log-requests \
  ${JUDGE_EXTRA_ARGS}
