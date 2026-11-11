#!/bin/bash
cd /root/work
GPUS=0,1 NGPUS=2 GPU_UTIL=0.5 RAY_CPUS=32 ALGO=grpo EXP=baseline_val FULL_BATCH_SIZE=8 PPO_MINI_BATCH_SIZE=8 VAL_BEFORE=True TOTAL_STEPS=1 TEST_FREQ=1000 SAVE_FREQ=-1 POLYEPO_SKIP_JUDGE_METRICS=1 EXTRA_ARGS="trainer.val_on_last_step=False" ./run_train.sh > logs/baseline_val_outer.log 2>&1
for p in $(pgrep -f "ray_baseline_val"); do kill $(pstree -p $p | grep -o "([0-9]*)" | tr -d "()") 2>/dev/null; done; sleep 15
export GPUS=0,1 NGPUS=2 ALGO=polyepo TOTAL_STEPS=2000 TEST_FREQ=20 SAVE_FREQ=20 JUDGE_JSON_SCHEMA=1 LOGP_MAX_TOK=32768 ACTOR_MAX_TOK=24576
EXP=polyepo_qwen3_4b VAL_BEFORE=False nohup ./run_train.sh > logs/polyepo_outer.log 2>&1 &
sleep 120
exec ./watchdog.sh polyepo_qwen3_4b
