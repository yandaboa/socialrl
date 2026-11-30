#!/bin/bash
# On the pod: turn a run's latest (or given) trainer checkpoint into a plain Hugging Face model directory
# /workspace/ckpt/RUN/hf/stepN (bf16 safetensors, ~3.4 GB for Qwen3-1.7B), which vLLM / transformers load directly.
# Usage: export_hf.sh RUN [STEP]
R=${1:?run}; O=/workspace/ckpt/$R; S=${2:-$(cat $O/ckpt/latest_checkpointed_iteration.txt)}
. /workspace/s3verl/venv/bin/activate
B=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3-1.7B/snapshots/* | head -1)
python3 /workspace/sync_comm/verl_s3/fsdp_ckpt_to_hf.py $O/ckpt/global_step_$S/actor $B $O/hf/step$S 2>&1 | grep -vi warn | tail -3
python3 - <<PY
import torch
from safetensors.torch import load_file
sd = load_file("$O/hf/step$S/model.safetensors")
bad = [k for k, v in sd.items() if not torch.isfinite(v.float()).all()]
print("EXPORTED $R step $S:", len(sd), "tensors,", "NON-FINITE: %s" % bad[:3] if bad else "all finite")
PY
