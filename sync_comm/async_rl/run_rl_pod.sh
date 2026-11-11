#!/bin/bash
# mi355x-4 pod (native vLLM 0.32): judge + trainer on GPU 0, policy servers on GPUs 1-3; Poly-EPO RL on the s3 coord_min arm.
S=/workspace/sync_comm; A=$S/async_rl; OUT=${OUT:-/workspace/ckpt/s3_rl}; LOGS=$S/logs; mkdir -p $OUT $LOGS
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 PYTHONPATH=$S CLUSTER_PROMPTS=$S/cluster_prompts.py
pkill -f "rl_train.py"; pkill -f "vllm serve"; sleep 3; pkill -9 -f EngineCore; sleep 2
HIP_VISIBLE_DEVICES=0 nohup vllm serve Qwen/Qwen3-4B-Instruct-2507 --served-model-name judge --host 127.0.0.1 --port 8100 --dtype bfloat16 --gpu-memory-utilization 0.3 \
  --max-model-len 65536 --max-num-seqs 128 --max-num-batched-tokens 32768 --enable-prefix-caching > $LOGS/rl_judge.log 2>&1 &
urls=()
for g in 1 2 3; do
  VLLM_SERVER_DEV_MODE=1 HIP_VISIBLE_DEVICES=$g nohup vllm serve ${POLICY_INIT:-Qwen/Qwen3.5-4B} --served-model-name policy --host 127.0.0.1 --port $((8200+g)) --dtype bfloat16 \
    --gpu-memory-utilization 0.85 --max-model-len 16384 --max-num-seqs ${MAXSEQS:-192} --max-num-batched-tokens ${MAXBATCH:-4096} --enable-prefix-caching --seed 0 \
    --worker-extension-cls async_rl.weight_ext.WeightReloader > $LOGS/rl_policy_$g.log 2>&1 &
  urls+=("http://127.0.0.1:$((8200+g))/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
for i in $(seq 120); do sleep 10; ok=1; for p in 8100 8201 8202 8203; do curl -s -m 5 localhost:$p/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
[ $ok != 1 ] && { echo "servers failed"; exit 1; }
echo "servers up $(date -u)"
cd $S
HIP_VISIBLE_DEVICES=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True exec python3 $A/rl_train.py --harness s3 --urls $URLS --judge-url http://127.0.0.1:8100/v1 --out $OUT \
  --data /workspace/data/polaris/polaris-data-53K.jsonl --eval-prompts $S/prompts.json ${RL_ARGS:-}
