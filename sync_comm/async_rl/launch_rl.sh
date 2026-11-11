#!/bin/bash
# launch the real RL run (fresh servers + trainer); safe to call over ssh (pkill patterns live in this file, not on the ssh command line)
pkill -f "rl_train.py"; sleep 2
cd /root/work/sync_comm
V=029 OUT=${OUT:-/root/work/ckpt/async_rl} RL_ARGS="${RL_ARGS:---gen-tokens 6144 --resp-max 8192 --micro-tokens 32768 --train-prompt claim --batch 64 --mini 32 --steps 1000}" setsid nohup bash async_rl/run_rl.sh > logs/rl_main.out 2>&1 < /dev/null &
sleep 2; echo "RL launched $(date -u)"
