#!/bin/bash
# restart Poly-EPO (fast code) with new judge/rollout settings; env: JUDGE_UTIL JUDGE_MAX_BATCHED POLYEPO_STREAM_JUDGE GPU_UTIL ...
cd /root/work
./stop_exp.sh polyepo_qwen3_4b
n=$(ls logs/train_polyepo_qwen3_4b.restart*.log | grep -o "restart[0-9]*" | tr -dc "0-9\n" | sort -n | tail -1); cp logs/train_polyepo_qwen3_4b.log logs/train_polyepo_qwen3_4b.restart$((n+1)).log
./restart_judges.sh
./launch_polyepo_fast.sh
