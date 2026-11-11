#!/bin/bash
# Wait for Dr.GRPO to finish, then move Poly-EPO to all 4 GPUs (judge replica on every GPU), resuming from its latest checkpoint.
cd /root/work
log() { echo "$(date) $*" >> logs/switch_4gpu.log; }
log "waiting for drgrpo to finish"
while pgrep -f "experiment_name=drgrpo_qwen3_4b( |$)" >/dev/null || pgrep -f "watchdog.sh drgrpo_qwen3_4b" >/dev/null; do sleep 60; done
log "drgrpo done: $(grep -o "step:[0-9]* " logs/train_drgrpo_qwen3_4b.log | tail -1)"
# wait (max 30 min) for the next Poly-EPO checkpoint so little work is lost
last=$(cat ckpt/polyepo_qwen3_4b/latest_checkpointed_iteration.txt)
for i in $(seq 30); do [ "$(cat ckpt/polyepo_qwen3_4b/latest_checkpointed_iteration.txt)" != "$last" ] && break; sleep 60; done
sleep 60
./stop_exp.sh drgrpo_qwen3_4b >> logs/switch_4gpu.log 2>&1
log "switching at ckpt $(cat ckpt/polyepo_qwen3_4b/latest_checkpointed_iteration.txt)"
export GPUS=0,1,2,3 NGPUS=4 JUDGE_GPU_LIST="0 1 2 3"
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export POLYEPO_STREAM_JUDGE=${POLYEPO_STREAM_JUDGE:-1} GPU_UTIL=${GPU_UTIL:-0.3} JUDGE_UTIL=${JUDGE_UTIL:-0.33} JUDGE_MAX_BATCHED=${JUDGE_MAX_BATCHED:-32768}
export JUDGE_AITER=${JUDGE_AITER:-1} ROLLOUT_AITER=${ROLLOUT_AITER:-1} VERL_AITER_FA=${VERL_AITER_FA:-1}
./restart_polyepo.sh
log "launched 4-GPU Poly-EPO"
