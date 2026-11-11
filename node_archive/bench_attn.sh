#!/bin/bash
# bench_attn.sh <label> [extra env...]: temp judge on GPU2 port 8199, run judge_bench2 twice, stop server
source /root/work/env.sh
cd /root/work
label=$1; shift
for kv in "$@"; do export "$kv"; done
JUDGE_GPUS=2 JUDGE_PORT=8199 JUDGE_GPU_UTIL=0.2 ./run_judge4b_cg.sh > logs/bench_attn_$label.log 2>&1 &
pid=$!
for i in $(seq 90); do sleep 5; curl -s -m 3 localhost:8199/v1/models >/dev/null && break; done
grep -m3 -i "attention backend\|cudagraph_mode\|downgrad\|not support" logs/bench_attn_$label.log | cut -c1-200
cd run
for r in 1 2; do JUDGE_BASE_URL=http://127.0.0.1:8199/v1 OUT=/root/work/run/judge_out_${label}_$r.json CONC=64 PYTHONPATH=/root/work/polyepo_fast python judge_bench2.py 2>&1 | grep RESULT | sed "s/^/$label /"; done
kill $pid; sleep 15; kill -9 $pid 2>/dev/null
