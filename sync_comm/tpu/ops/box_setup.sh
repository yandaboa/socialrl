#!/bin/bash
# On a plain CUDA machine (no vLLM image, no root needed), once: everything run_rl_gpu.sh needs, under the directory that holds
# sync_comm (push the code first: s3_math/ops/push.sh HOST ROOT). A uv venv with vLLM and the grading packages, the base model
# (tokenizer), the judge model, and the SFT checkpoint from the public Hugging Face repo. No verl: the lean loop does not use it.
# Usage: bash ROOT/sync_comm/tpu/ops/box_setup.sh [VLLM=0.34.0]        Log: ROOT/logs/box_setup.log
W=$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd); V=${1:-0.34.0}; mkdir -p $W/logs $W/ckpt/sft_r1 $W/models $W/hf_cache; cd $W
[ -x $W/venv/bin/python ] || uv venv --python 3.12 $W/venv || exit 1
uv pip install -q --python $W/venv/bin/python "vllm==$V" math-verify==0.9.0 latex2sympy2_extended==1.11.0 antlr4-python3-runtime==4.13.2 \
  fla-core==0.6.0 flash-linear-attention==0.6.0 pandas pyarrow httpx openai safetensors hf_xet || exit 1
. $W/venv/bin/activate; export HF_HOME=$W/hf_cache HF_XET_HIGH_PERFORMANCE=1
for m in Qwen/Qwen3.5-4B-Base Qwen/Qwen3-4B-Instruct-2507; do hf download $m > /dev/null 2>&1 && echo "OK $m" || echo "FAIL $m"; done
ln -sfn $(ls -d $W/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/* | head -1) $W/models/base
ln -sfn $(ls -d $W/hf_cache/hub/models--Qwen--Qwen3-4B-Instruct-2507/snapshots/* | head -1) $W/models/judge
n=${SFT:-update_45}
[ -f $W/ckpt/sft_r1/$n/model.safetensors ] || { hf download yandabao/s3-diversity-marl --include "math/sft/$n/*" --local-dir $W/dl > /dev/null 2>&1; mv $W/dl/math/sft/$n $W/ckpt/sft_r1/ && rm -rf $W/dl; }
du -shL $W/models/base $W/models/judge $W/ckpt/sft_r1/$n
python3 -c "import torch, vllm, transformers, math_verify, pandas, httpx, openai, fla; print('VERSIONS torch', torch.__version__, 'vllm', vllm.__version__, 'transformers', transformers.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.device_count())"
echo SETUP_DONE
