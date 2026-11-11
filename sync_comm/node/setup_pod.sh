#!/bin/bash
# mi355x-4 pod: native ROCm vLLM. Prepare models and packages.
set -x
export HF_HOME=/workspace/hf_cache; mkdir -p /workspace/sync_comm/out /workspace/sync_comm/logs $HF_HOME
pip install -q math-verify 2>&1 | tail -1
python3 -c "import math_verify; print('math_verify ok')"
python3 -c "from huggingface_hub import snapshot_download; print(snapshot_download('Qwen/Qwen3.5-4B')); print(snapshot_download('Qwen/Qwen3-4B-Instruct-2507'))" 2>&1 | tail -2
echo SETUP_POD DONE
