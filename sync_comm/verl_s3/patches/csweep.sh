#!/bin/bash
# s3 rollout throughput vs concurrency on ONE GPU with the fast backend (aiter unified attn + MTP2 + streamed pieces),
# realistic workload (Polaris teams, 6144 allowance). teams=T -> 8T agents concurrently on the GPU.
for p in $(pgrep -f "vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port 8310"); do kill $p; done; sleep 8
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 CLUSTER_PROMPTS=/workspace/sync_comm/cluster_prompts.py
VLLM_ROCM_USE_AITER=1 HIP_VISIBLE_DEVICES=0 setsid nohup vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port 8310 --dtype bfloat16 \
  --gpu-memory-utilization 0.6 --max-model-len 16384 --max-num-seqs 1024 --max-num-batched-tokens 16384 --enable-prefix-caching \
  --attention-backend ROCM_AITER_UNIFIED_ATTN --speculative-config '{"method":"mtp","num_speculative_tokens":2}' > /workspace/s3verl/bench/serve_csweep.log 2>&1 < /dev/null &
for i in $(seq 160); do sleep 5; curl -s -m 3 localhost:8310/v1/models >/dev/null && break; done
cd /workspace/sync_comm/verl_s3
for T in 4 8 16 32 48 64; do
  echo "teams=$T agents=$((T*8)) $(S3_STREAM=1 python3 diag_rollout.py --url http://127.0.0.1:8310/v1 --teams $T --out /workspace/s3verl/bench/csweep_$T.json 2>&1 | grep SUMMARY)"
done
for p in $(pgrep -f "vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port 8310"); do kill $p; done
echo SWEEPDONE
