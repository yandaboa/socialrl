#!/bin/bash
# 4 bf16 Qwen3.8-27B replicas (one per GPU) with a 40k context, for measuring full-length judge latency on this pod.
export HF_HOME=/workspace/hf_cache; B=/workspace/judge_bench
hf download Qwen/Qwen3.8-27B --exclude "*.gguf" > $B/logs/q38dl.log 2>&1 || { echo DLFAIL; tail -2 $B/logs/q38dl.log; exit 1; }
for g in 0 1 2 3; do
  HIP_VISIBLE_DEVICES=$g setsid nohup vllm serve Qwen/Qwen3.8-27B --served-model-name cand --host 127.0.0.1 --port $((8300+g)) --dtype bfloat16 --gpu-memory-utilization 0.85 \
    --max-model-len 40960 --max-num-seqs 128 --max-num-batched-tokens 65536 --enable-prefix-caching --attention-backend ROCM_AITER_UNIFIED_ATTN > $B/logs/q38local_$g.log 2>&1 < /dev/null &
done
for i in $(seq 1 120); do n=0; for g in 0 1 2 3; do curl -s -m 3 http://127.0.0.1:$((8300+g))/v1/models | grep -q cand && n=$((n+1)); done; [ $n = 4 ] && { echo "up after $((i*10))s"; exit 0; }; sleep 10; done
echo "NOT UP"; grep -E "Error" $B/logs/q38local_0.log | tail -2
