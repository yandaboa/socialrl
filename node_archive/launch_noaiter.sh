#!/bin/bash
# Poly-EPO rerun from step 350 (last pre-aiter checkpoint) with the fastest recipe minus aiter:
# DP=4 on all GPUs, CUDA-graph rollout, streaming judge (deferred collection), one CUDA-graph judge per GPU.
# aiter is off for the policy (rollout + training attention); the judge server keeps aiter (frozen evaluator, validated). See /home/yandabao/socialrl/AITER_ROLLOUT_BUG.md (local).
cd /root/work
export EXP=polyepo_qwen3_4b_noaiter ALGO=polyepo TOTAL_STEPS=850 SAVE_FREQ=50 TEST_FREQ=50 VAL_BEFORE=False MAX_CKPT_KEEP=null
export GPUS=0,1,2,3 NGPUS=4 GPU_UTIL=0.3 ENFORCE_EAGER=False ACTOR_MAX_TOK=24576 LOGP_MAX_TOK=32768
export JUDGE_GPU_LIST="0 1 2 3" JUDGE_UTIL=0.33 JUDGE_MAX_BATCHED=32768 JUDGE_AITER=1
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MAX_CONCURRENCY=128 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=2048
export POLYEPO_STREAM_JUDGE=1 POLYEPO_JUDGE_DEFER=1 ROLLOUT_AITER=0 VERL_AITER_FA=0 VLLM_ROCM_USE_AITER=0
unset GRAD_CKPT EXTRA_ARGS
./restart_judges.sh
export TRAIN_SCRIPT=./run_train_fast.sh
nohup ./run_train_fast.sh > logs/${EXP}_outer.log 2>&1 &
sleep 60
nohup ./watchdog_fast.sh $EXP > /dev/null 2>&1 &
