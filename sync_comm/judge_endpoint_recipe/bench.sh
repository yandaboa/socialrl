#!/bin/bash
# usage: bench.sh TAG  -> res/TAG_ramp.json, res/TAG_once.json (+ .txt summaries)
cd /workspace/judge_q38; S=sync_comm/results/s3base_who/samples; B=sync_comm/judge_engine/burst_bench.py
python3 $B http://127.0.0.1:8100/v1 $S --n 1024 --window 30 --arrival ramp --warmup 16 --out res/$1_ramp.json 2>&1 | tee res/$1_ramp.txt
python3 $B http://127.0.0.1:8100/v1 $S --n 1024 --arrival once --warmup 0 --out res/$1_once.json 2>&1 | tee res/$1_once.txt
