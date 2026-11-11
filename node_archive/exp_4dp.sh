#!/bin/bash
# Poly-EPO: training DP=4 on all GPUs, one judge replica co-located on each GPU
cd /root/work
export GPUS=0,1,2,3 NGPUS=4 JUDGE_GPU_LIST="0 1 2 3"
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export POLYEPO_STREAM_JUDGE=1 JUDGE_UTIL=${JUDGE_UTIL:-0.33} JUDGE_MAX_BATCHED=32768 JUDGE_AITER=1 ROLLOUT_AITER=1 VERL_AITER_FA=1
export GPU_UTIL=${GPU_UTIL:-0.3}
./restart_polyepo.sh
