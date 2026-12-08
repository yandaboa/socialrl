#!/bin/bash
# On a pod (CUDA image vllm-openai-cuda:v0.34.0-idle or the ROCm vLLM image), once: Python packages for grading, the policy and judge models.
python3 -m pip install -q --no-deps --break-system-packages math-verify==0.9.0 latex2sympy2_extended==1.11.0 antlr4-python3-runtime==4.13.2 2>&1 | tail -1
python3 -c "import math_verify, httpx, openai, pandas, safetensors; print('PKGS_OK')" || python3 -m pip install -q --break-system-packages pandas pyarrow httpx openai
export HF_HOME=/workspace/hf_cache HF_XET_HIGH_PERFORMANCE=1; mkdir -p /workspace/models /workspace/runs
for m in Qwen/Qwen3.5-4B-Base Qwen/Qwen3-4B-Instruct-2507; do hf download $m > /dev/null 2>&1 && echo "OK $m" || echo "FAIL $m"; done
ln -sfn $(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/* | head -1) /workspace/models/base
ln -sfn $(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3-4B-Instruct-2507/snapshots/* | head -1) /workspace/models/judge
ls -L /workspace/models/base | head -3; echo SETUP_DONE
