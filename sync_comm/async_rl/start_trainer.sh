#!/bin/bash
# (re)start only the trainer against already-running servers. usage: start_trainer.sh OUT_DIR LOG [extra rl_train args]
OUT=$1; LOG=$2; shift 2
pkill -f "rl_train.py"; sleep 3
cd /root/work/sync_comm
HIP_VISIBLE_DEVICES=0 EXTRA_PYTHONPATH=/root/work/sync_comm PYTHONUNBUFFERED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True setsid nohup /root/work/rootfs/run${V:-029}.sh python /root/work/sync_comm/async_rl/rl_train.py \
  --urls http://127.0.0.1:8201/v1,http://127.0.0.1:8202/v1,http://127.0.0.1:8203/v1 --judge-url http://127.0.0.1:8100/v1 --out $OUT "$@" > $LOG 2>&1 < /dev/null &
sleep 2; pgrep -af "rl_train.py" | grep -v pgrep | wc -l
