#!/bin/bash
# Relaunch: 4 judge replicas (4B-Instruct, eager, util 0.3) + Poly-EPO (GPUs 0,1, resume @200) + Dr.GRPO (GPUs 2,3, resume @340), both with CUDA graphs.
cd /root/work; source env.sh
kill $(pgrep -f "main_ppo") 2>/dev/null; sleep 5; ray stop --force >/dev/null 2>&1
kill $(pgrep -f "served-model-name judge") 2>/dev/null; sleep 8
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.3 nohup ./run_judge4b.sh > logs/judge4b_$g.log 2>&1 & done
for i in $(seq 1 80); do sleep 5; ok=1; for p in 8100 8101 8102 8103; do curl -s -m 2 http://127.0.0.1:$p/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
echo "judges up: $ok"
export TOTAL_STEPS=850 TEST_FREQ=50 SAVE_FREQ=50 ENFORCE_EAGER=False GPU_UTIL=0.35 LOGP_MAX_TOK=32768 ACTOR_MAX_TOK=24576 VAL_BEFORE=False
export JUDGE_BASE_URL="http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1" JUDGE_MAX_CONCURRENCY=512 JUDGE_JSON_SCHEMA=1
GPUS=0,1 NGPUS=2 ALGO=polyepo EXP=polyepo_qwen3_4b nohup ./run_train.sh > logs/polyepo_outer.log 2>&1 &
sleep 20
GPUS=2,3 NGPUS=2 ALGO=grpo EXP=drgrpo_qwen3_4b POLYEPO_SKIP_JUDGE_METRICS=1 nohup ./run_train.sh > logs/drgrpo_outer.log 2>&1 &
sleep 60
( export GPUS=0,1 NGPUS=2 ALGO=polyepo; nohup ./watchdog.sh polyepo_qwen3_4b > /dev/null 2>&1 & )
( export GPUS=2,3 NGPUS=2 ALGO=grpo POLYEPO_SKIP_JUDGE_METRICS=1; nohup ./watchdog.sh drgrpo_qwen3_4b > /dev/null 2>&1 & )
nohup ./refresh_results.sh > /dev/null 2>&1 &
echo RELAUNCHED
