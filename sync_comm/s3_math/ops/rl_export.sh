#!/bin/bash
# On the pod: rebuild the latest RL checkpoint of RUN as a BF16 HF model directory under /workspace/export/RUN_stepN
# (verl keeps only sharded FSDP files plus optimizer state, about 57 GB a checkpoint). Prints the directory.
# Usage: ops/rl_export.sh RUN [BASE=/workspace/ckpt/sft_r1/update_45]
RUN=${1:?}; BASE=${2:-/workspace/ckpt/sft_r1/update_45}; C=/workspace/ckpt/$RUN/ckpt
N=$(cat $C/latest_checkpointed_iteration.txt); OUT=/workspace/export/${RUN}_step$N; mkdir -p /workspace/export
[ -f $OUT/model.safetensors ] || { . /workspace/s3verl/venv/bin/activate; python3 /workspace/sync_comm/verl_s3/fsdp_ckpt_to_hf.py $C/global_step_$N/actor $BASE $OUT.tmp >&2 && mv $OUT.tmp $OUT; }
[ -f $OUT/model.safetensors ] && echo $OUT
