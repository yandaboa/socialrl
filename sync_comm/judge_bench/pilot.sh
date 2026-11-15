#!/bin/bash
B=/workspace/judge_bench; export HF_HOME=/workspace/hf_cache
HIP_VISIBLE_DEVICES=0 setsid nohup vllm serve Qwen/Qwen3-4B-Instruct-2507 --served-model-name cand --host 127.0.0.1 --port 8200 --dtype bfloat16 --gpu-memory-utilization 0.85 --max-model-len 32768 --max-num-seqs 128 --enable-prefix-caching --tensor-parallel-size 1 > $B/logs/pilot.log 2>&1 &
SP=$!; for i in $(seq 1 120); do curl -s -m 5 http://127.0.0.1:8200/v1/models | grep -q cand && break; sleep 5; done; echo "up after $((i*5))s"
for p in rubric strict cc pair; do python3 $B/run_judge.py --base-url http://127.0.0.1:8200/v1 --model cand --protocol $p --think off --items $B/items_pilot.jsonl --out $B/logs/pilot_$p.jsonl; done
kill -TERM -$SP; sleep 6; kill -KILL -$SP 2>/dev/null; head -c 600 $B/logs/pilot_pair.jsonl; echo; head -c 300 $B/logs/pilot_cc.jsonl
