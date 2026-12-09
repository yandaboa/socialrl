#!/bin/bash
# On the pod, next to a training run: keep the checkpoints of the listed steps as BF16 Hugging Face model directories
# (/workspace/export/RUN_stepN, about 9 GB each). verl keeps only the latest trainer checkpoint (57 GB), so without this the
# intermediate checkpoints are gone when the run ends. BASE supplies config and tokenizer: the model the run started from.
# Usage: RUN=name BASE=/workspace/ckpt/sft_r1/update_45 [KEEP="40 80 120 160 200"] setsid nohup ops/rl_keep.sh > LOG 2>&1 &
# SAVE_FREQ of the run must divide every step in KEEP. Exits after the last one.
RUN=${RUN:?}; BASE=${BASE:?}; KEEP=${KEEP:-"40 80 120 160 200"}; C=/workspace/ckpt/$RUN/ckpt; last=$(echo $KEEP | tr ' ' '\n' | sort -n | tail -1)
while true; do
  N=$(cat $C/latest_checkpointed_iteration.txt 2>/dev/null)
  if [ -n "$N" ] && echo " $KEEP " | grep -q " $N " && [ ! -f /workspace/export/${RUN}_step$N/model.safetensors ]; then
    sleep 30      # let the trainer finish writing
    d=$(bash /workspace/sync_comm/s3_math/ops/rl_export.sh $RUN $BASE 2>> /workspace/logs/export_$RUN.log | tail -1)
    echo "$(date -u) step $N -> ${d:-EXPORT FAILED (see /workspace/logs/export_$RUN.log)}"
  fi
  [ -f /workspace/export/${RUN}_step$last/model.safetensors ] && { echo "$(date -u) all kept"; exit 0; }
  sleep 60
done
