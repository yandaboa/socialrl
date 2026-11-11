#!/bin/bash
# Usage: JUDGE_GPU_LIST="0 1 2 3" JUDGE_UTIL=0.33 ./start_judges.sh
cd /root/work; mkdir -p logs
pkill -f "[v]llm serve" 2>/dev/null; sleep 3
for g in ${JUDGE_GPU_LIST:-0 1 2 3}; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=${JUDGE_UTIL:-0.33} setsid nohup ./run_judge.sh > logs/judge_$g.log 2>&1 < /dev/null & done
for i in $(seq 90); do sleep 10; ok=1; for g in ${JUDGE_GPU_LIST:-0 1 2 3}; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && { echo "judges up"; exit 0; }; done
echo "judges FAILED to come up"; exit 1
