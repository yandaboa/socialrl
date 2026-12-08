#!/bin/bash
# On the pod: wait for a checkpoint directory, serve it on the given GPUs, evaluate it (ops/eval.sh), stop the servers.
# Usage: ops/eval_ckpt.sh CKPT_DIR TAG "0 1" [SETS]      (ports 8210 + gpu)
CK=${1:?}; TAG=${2:?}; GPUS=${3:?}; SETS=${4:-"math500_val:100 polaris_test:300"}; cd /workspace/sync_comm/s3_math
until [ -f $CK/model.safetensors ] && [ -f $CK/config.json ]; do sleep 15; done; sleep 20
U=""; for g in $GPUS; do bash ops/serve.sh $CK policy $((8210+g)) $g & U="${U}http://127.0.0.1:$((8210+g))/v1,"; done; wait
bash ops/eval.sh $TAG "$U" "$SETS"
for g in $GPUS; do for pid in $(pgrep -f "[v]llm serve.*--port $((8210+g)) "); do kill $pid; done; done
