#!/bin/bash
# usage: stress2.sh GPU MODE(async|sync) [EXTRA vllm args]   -> runs a server on GPU and a load test; prints fault count
G=$1; MODE=$2; shift 2; EXTRA="$*"; P=$((8200+G)); L=/root/work/sync_comm/logs/stress_${MODE}_$G.log
MODEL=Qwen/Qwen3.5-4B NAME=qwen3p5_4b_v019 GPU=$G PORT=$P MAXSEQS=${MAXSEQS:-384} PREFIX=--enable-prefix-caching EXTRA="$EXTRA" nohup /root/work/rootfs/serve019.sh > $L 2>&1 &
for i in $(seq 80); do sleep 10; curl -s -m 3 localhost:$P/v1/models >/dev/null && break; done
source /root/work/env.sh; cd /root/work/sync_comm
if [ $MODE = async ]; then
  timeout 1500 python gen_async.py --model qwen3p5_4b_v019 --model-path Qwen/Qwen3.5-4B --tokenizer Qwen/Qwen3-4B-Base --urls http://127.0.0.1:$P/v1 --prompts /root/work/passk_eval/prompts.json --set math_500 --cond async --teams 2 --limit 40 --teams-inflight ${TI:-40} --boundary stop --out /root/work/sync_comm/out/tests/_stress_$G.pkl 2>&1 | grep -v Warning | tail -2
else
  timeout 1500 python gen_sync.py --model qwen3p5_4b_v019 --model-path Qwen/Qwen3.5-4B --tokenizer Qwen/Qwen3-4B-Base --urls http://127.0.0.1:$P/v1 --prompts /root/work/passk_eval/prompts.json --set math_500 --cond indep --teams 4 --limit 40 --thinking 0 --concurrency 384 --out /root/work/sync_comm/out/tests/_stress_sync_$G.pkl 2>&1 | grep -v Warning | tail -2
fi
echo "GPU $G MODE $MODE MAXSEQS=${MAXSEQS:-384} TI=${TI:-40} EXTRA[$EXTRA] faults: $(grep -c 'Memory access fault\|died unexpectedly' $L)  http500: $(grep -c ' 500 ' $L)  aborts: $(grep -c -i 'abort' $L)"
pkill -f "^/root/work/rootfs/proot.*--port $P"; sleep 3
