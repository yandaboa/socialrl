#!/bin/bash
# Poly-EPO + shared board (multi-agent) on 4x B300, from the step-500 Poly-EPO checkpoint (fresh optimizer).
cd /root/work
export JUDGE_GPU_LIST="0 1 2 3" JUDGE_UTIL=${JUDGE_UTIL:-0.3}
./start_judges.sh || exit 1
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MAX_CONCURRENCY=128 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=2048
export POLYEPO_STREAM_JUDGE=1 POLYEPO_JUDGE_DEFER=1 POLYEPO_BOARD=${POLYEPO_BOARD:-1}
export ALGO=polyepo EXP=${EXP:-polyepo_board} MODEL_PATH=${MODEL_PATH:-/root/work/models/polyepo_500}
export TOTAL_STEPS=${TOTAL_STEPS:-400} SAVE_FREQ=${SAVE_FREQ:-25} TEST_FREQ=${TEST_FREQ:-50} VAL_BEFORE=${VAL_BEFORE:-True} MAX_CKPT_KEEP=null
export GPUS=0,1,2,3 NGPUS=4 GPU_UTIL=${GPU_UTIL:-0.3} ENFORCE_EAGER=False MAX_BATCHED=16384
export PROMPT_LEN=2048 RESP_LEN=${RESP_LEN:-5120} ACTOR_MAX_TOK=${ACTOR_MAX_TOK:-49152} LOGP_MAX_TOK=${LOGP_MAX_TOK:-98304}
export VERL_VLLM_SLEEP=0
mkdir -p logs
setsid nohup ./run_train.sh > logs/launch_${EXP}.out 2>&1 < /dev/null &
echo "launched $EXP"
