#!/bin/bash
cd /root/work
export GPUS=${GPUS:-0,1} NGPUS=${NGPUS:-2} ALGO=polyepo EXP=polyepo_qwen3_4b TOTAL_STEPS=850 SAVE_FREQ=25 TEST_FREQ=50 VAL_BEFORE=False
export GPU_UTIL=${GPU_UTIL:-0.35} ENFORCE_EAGER=${ENFORCE_EAGER:-False} ACTOR_MAX_TOK=${ACTOR_MAX_TOK:-24576} LOGP_MAX_TOK=${LOGP_MAX_TOK:-32768}
export JUDGE_BASE_URL=${JUDGE_BASE_URL:-http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1} JUDGE_MAX_CONCURRENCY=${JUDGE_MAX_CONCURRENCY:-128} JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=${JUDGE_MAX_TOKENS:-2048}
export TRAIN_SCRIPT=./run_train_fast.sh
nohup ./run_train_fast.sh > logs/polyepo_qwen3_4b_outer.log 2>&1 &
sleep 60
nohup ./watchdog_fast.sh polyepo_qwen3_4b > /dev/null 2>&1 &
