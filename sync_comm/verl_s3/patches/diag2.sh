#!/bin/bash
# restart test server on GPU0:8310 (aiter + unified attention + $SERVER_ARGS), run the s3 rollout diagnostic
for p in $(pgrep -f "vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port 8310"); do kill $p; done; sleep 8
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 CLUSTER_PROMPTS=/workspace/sync_comm/cluster_prompts.py
VLLM_ROCM_USE_AITER=1 HIP_VISIBLE_DEVICES=0 setsid nohup vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port 8310 --dtype bfloat16 --gpu-memory-utilization 0.45 --max-model-len 16384 --max-num-seqs 256 --max-num-batched-tokens ${MAXB:-8192} --enable-prefix-caching --attention-backend ROCM_AITER_UNIFIED_ATTN $SERVER_ARGS > /workspace/s3verl/bench/serve_diag2.log 2>&1 < /dev/null &
for i in $(seq 120); do sleep 5; curl -s -m 3 localhost:8310/v1/models >/dev/null && break; done
cd /workspace/sync_comm/verl_s3
S3_STREAM=${STREAM:-1} python3 diag_rollout.py --url http://127.0.0.1:8310/v1 --teams 16 --out /workspace/s3verl/bench/diag_${TAG}.json 2>&1 | grep SUMMARY
