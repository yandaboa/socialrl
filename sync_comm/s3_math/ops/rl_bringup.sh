#!/bin/bash
# LOCAL: prepare a fresh pod for the math RL runs: code, packages and models (ops/pod_setup.sh), the verl venv (ops/rl_setup.sh),
# and the SFT checkpoint under /workspace/ckpt/sft_r1 (on ROCm with the base model's MTP head put back, ops/graft_mtp.py).
# Usage: ops/rl_bringup.sh HOST [CKPT=~/models/s3math_sft_r1_u45/update_45]   (CKPT not on this machine: downloaded on the pod from Hugging Face)     Logs on the pod: /workspace/logs/{pod,rl}_setup.log
H=${1:?host}; C=${2:-$HOME/models/s3math_sft_r1_u45/update_45}; D=$(dirname "$(readlink -f "$0")"); S="ssh -o ConnectTimeout=30 $H"
bash $D/push.sh $H || exit 1
$S 'mkdir -p /workspace/logs /workspace/ckpt/sft_r1; bash /workspace/sync_comm/s3_math/ops/pod_setup.sh > /workspace/logs/pod_setup.log 2>&1; tail -3 /workspace/logs/pod_setup.log'
$S 'bash /workspace/sync_comm/s3_math/ops/rl_setup.sh > /workspace/logs/rl_setup.log 2>&1; tail -3 /workspace/logs/rl_setup.log'
n=$(basename $C)
if [ -d "$C" ]; then $S "[ -f /workspace/ckpt/sft_r1/$n/model.safetensors ]" || tar cf - -C $(dirname $C) $n | $S 'tar xf - -C /workspace/ckpt/sft_r1'
else   # no local copy: take the SFT checkpoint from the public Hugging Face repo (math/sft/<name>)
  $S "[ -f /workspace/ckpt/sft_r1/$n/model.safetensors ] || { export HF_HOME=/workspace/hf_cache HF_XET_HIGH_PERFORMANCE=1; hf download yandabao/s3-diversity-marl --include 'math/sft/$n/*' --local-dir /workspace/dl > /workspace/logs/dl_sft.log 2>&1 && mv /workspace/dl/math/sft/$n /workspace/ckpt/sft_r1/$n; }"
fi
$S "du -sh /workspace/ckpt/sft_r1/$n; command -v nvidia-smi > /dev/null || { . /workspace/s3verl/venv/bin/activate; python3 /workspace/sync_comm/s3_math/ops/graft_mtp.py /workspace/ckpt/sft_r1/$n /workspace/models/base; }"
echo BRINGUP_DONE
