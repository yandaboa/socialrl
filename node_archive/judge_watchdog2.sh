#!/bin/bash
cd /root/work
while true; do
  for g in ${JUDGE_GPU_LIST:-0 1}; do p=$((8100+g))
    if ! curl -s -m 10 http://127.0.0.1:$p/v1/models >/dev/null; then sleep 20
      if ! curl -s -m 10 http://127.0.0.1:$p/v1/models >/dev/null; then
        echo "$(date) judge $g unresponsive; restarting" >> logs/watchdog_judge.log
        kill $(pgrep -f "port $p ") 2>/dev/null; sleep 10
        JUDGE_GPUS=$g JUDGE_PORT=$p JUDGE_GPU_UTIL=${JUDGE_UTIL:-0.25} nohup ${JUDGE_SCRIPT:-./run_judge4b_cg.sh} > logs/judge4b_$g.log 2>&1 &
        sleep 120
      fi
    fi
  done; sleep 60
done
