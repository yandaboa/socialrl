#!/bin/bash
# stop our test/judge vLLM servers, then launch a short RL run with all speedups into /workspace/ckpt/s3verl_fast
for p in $(pgrep -f "vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port 83"); do kill $p; done
for p in $(pgrep -f "vllm serve Qwen/Qwen3-4B-Instruct-2507 --served-model-name judge"); do kill $p; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 10; rm -f /dev/shm/verl_weights_*
O=${O:-/workspace/ckpt/s3verl_fast}; mkdir -p $O; [ -d $O/data ] || cp -r /workspace/ckpt/s3verl/data $O/
cd /workspace/sync_comm/verl_s3 && JUDGE_GPUS="${JUDGE_GPUS:-0 1 2 3}" JUDGE_UTIL=${JUDGE_UTIL:-0.1} COMPILE=${COMPILE:-False} GRAD_CKPT=${GRAD_CKPT:-True} ACTOR_MAX_TOK=${ACTOR_MAX_TOK:-65536} OUT=$O STEPS=${STEPS:-5} VAL_BEFORE=${VAL_BEFORE:-False} SAVE_FREQ=-1 EXP=${EXP:-fast} setsid nohup ./run_verl_s3.sh > $O/outer.log 2>&1 < /dev/null &
echo launched
