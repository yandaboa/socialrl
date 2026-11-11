#!/bin/bash
# Poly-EPO: training on GPUs 0,1, judges on dedicated GPUs 2,3; extra knobs via env
cd /root/work
export GPUS=0,1 NGPUS=2 JUDGE_GPU_LIST="2 3" JUDGE_BASE_URL=http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export POLYEPO_STREAM_JUDGE=1 JUDGE_UTIL=${JUDGE_UTIL:-0.8} JUDGE_MAX_BATCHED=32768 JUDGE_AITER=1 ROLLOUT_AITER=1 VERL_AITER_FA=1
export GPU_UTIL=${GPU_UTIL:-0.5}
./restart_polyepo.sh
