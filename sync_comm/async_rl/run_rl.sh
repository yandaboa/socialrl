#!/bin/bash
# Poly-EPO RL with async messaging on the MI355X node: judge (GPU0, small) + trainer (GPU0) + 3 policy servers (GPU1-3), all in the vLLM 0.19 image via proot.
S=/root/work/sync_comm; A=$S/async_rl; V=${V:-029}; OUT=${OUT:-/root/work/ckpt/async_rl}; LOGS=$S/logs; mkdir -p $OUT $LOGS
bash $S/kill_servers.sh
export EXTRA_PYTHONPATH=$S
# judge: Qwen3-4B-Instruct-2507, same prompt as training, JSON-schema output
MODEL=Qwen/Qwen3-4B-Instruct-2507 NAME=judge GPU=0 PORT=8100 UTIL=0.3 MAXLEN=65536 MAXSEQS=128 PARSER=hermes EXTRA="--max-num-batched-tokens 32768" PREFIX=--enable-prefix-caching nohup /root/work/rootfs/serve$V.sh > $LOGS/rl_judge.log 2>&1 &
urls=()
for g in 1 2 3; do
  VLLM_SERVER_DEV_MODE=1 MODEL=${POLICY_INIT:-Qwen/Qwen3.5-4B} NAME=policy GPU=$g PORT=$((8200+g)) MAXSEQS=128 EXTRA="--max-num-batched-tokens 2048 --worker-extension-cls async_rl.weight_ext.WeightReloader" PREFIX=--enable-prefix-caching nohup /root/work/rootfs/serve$V.sh > $LOGS/rl_policy_$g.log 2>&1 &
  urls+=("http://127.0.0.1:$((8200+g))/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
for i in $(seq 90); do sleep 10; ok=1; for p in 8100 8201 8202 8203; do curl -s -m 5 localhost:$p/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
[ $ok != 1 ] && { echo "servers failed"; exit 1; }
echo "servers up $(date -u)"
HIP_VISIBLE_DEVICES=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True exec /root/work/rootfs/run$V.sh python $A/rl_train.py --urls $URLS --judge-url http://127.0.0.1:8100/v1 --out $OUT ${RL_ARGS:-}
