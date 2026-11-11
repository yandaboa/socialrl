#!/bin/bash
# restart the two judge replicas (GPUs 0,1) under judge_watchdog2 (CUDA graph variant by default)
cd /root/work
kill $(pgrep -f "judge_watchdog") 2>/dev/null
for p in 8100 8101 8102 8103; do kill $(pgrep -f "port $p ") 2>/dev/null; done
sleep 20
for g in ${JUDGE_GPU_LIST:-0 1}; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=${JUDGE_UTIL:-0.25} nohup ${JUDGE_SCRIPT:-./run_judge4b_cg.sh} > logs/judge4b_$g.log 2>&1 & done
for i in $(seq 60); do sleep 10; ok=1; for g in ${JUDGE_GPU_LIST:-0 1}; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
echo "judges up after $((i*10))s"
nohup ./judge_watchdog2.sh > /dev/null 2>&1 &
