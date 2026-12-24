#!/bin/bash
# On the TPU VM (v6e, runtime v2-alpha-tpuv6e), once per VM: two Python 3.12 environments and the models.
#   ~/work/venv_train  torch_tpu (TorchTPU) + transformers: the trainer and the probes
#   ~/work/venv_serve  vllm-torchtpu: the rollout and judge servers (it pins its own torch / torch_tpu / vllm)
# Models go to ~/work/hf_cache; with BUCKET set (gs://.../<name>) the cache is restored from $BUCKET/hf_cache when it is there and
# copied to it afterwards, so that the next VM does not download from the Hub again.
# Usage: vm_setup.sh [train] [serve] [models]      (default: all three)
W=$HOME/work; mkdir -p $W/logs $W/hf_cache; export PATH=$HOME/.local/bin:$PATH HF_HOME=$W/hf_cache HF_XET_HIGH_PERFORMANCE=1
WHAT=${*:-train serve models}
# compile caches of the servers and the trainer, kept in a bucket between VMs (CACHE_BUCKET=gs://.../<name>/cache; ops/cache_sync.sh fills it)
[ -n "${CACHE_BUCKET:-}" ] && { mkdir -p $W/cache; gcloud storage rsync -r $CACHE_BUCKET $W/cache > /dev/null 2>&1 && echo "CACHE_RESTORED $(du -sh $W/cache | cut -f1)"; }
command -v uv > /dev/null || { curl -LsSf https://astral.sh/uv/install.sh | sh > /dev/null 2>&1; }
for w in $WHAT; do case $w in
train)
  [ -d $W/venv_train ] || uv venv -q --python 3.12 $W/venv_train
  VIRTUAL_ENV=$W/venv_train uv pip install -q --extra-index-url https://download.pytorch.org/whl/cpu "torch>=2.11,<2.16" torch_tpu transformers safetensors numpy pandas pyarrow httpx openai \
    "huggingface_hub[cli]" math-verify==0.9.0 latex2sympy2_extended==1.11.0 antlr4-python3-runtime==4.13.2 2>&1 | tail -3
  $W/venv_train/bin/python -c "import torch, transformers; print('TRAIN_ENV torch', torch.__version__, 'transformers', transformers.__version__); import torch_tpu; print('torch_tpu', getattr(torch_tpu, '__version__', '?'))" 2>&1 | tail -2 ;;
serve)
  [ -d $W/venv_serve ] || uv venv -q --python 3.12 $W/venv_serve
  UV_TORCH_BACKEND=cpu VIRTUAL_ENV=$W/venv_serve uv pip install -q vllm-torchtpu 2>&1 | tail -3
  $W/venv_serve/bin/python -c "import vllm, torch; print('SERVE_ENV vllm', vllm.__version__, 'torch', torch.__version__)" 2>&1 | tail -1 ;;
models)
  [ -n "${BUCKET:-}" ] && gcloud storage ls $BUCKET/hf_cache/hub > /dev/null 2>&1 && gcloud storage rsync -r $BUCKET/hf_cache/hub $W/hf_cache/hub 2>&1 | tail -1
  HF=$W/venv_train/bin/hf
  for m in ${MODELS:-Qwen/Qwen3.5-4B-Base Qwen/Qwen3-4B-Instruct-2507}; do $HF download $m > /dev/null 2>&1 && echo "MODEL_OK $m" || echo "MODEL_FAIL $m"; done
  [ -n "${BUCKET:-}" ] && gcloud storage rsync -r $W/hf_cache/hub $BUCKET/hf_cache/hub 2>&1 | tail -1
  # the math SFT checkpoint every RL run starts from (public repo) -> ~/work/ckpt/math/sft/update_45
  [ "${SFT:-1}" = 1 ] && { $HF download ${SFT_REPO:-yandabao/s3-diversity-marl} --include "${SFT_PATH:-math/sft/update_45}/*" --local-dir $W/ckpt > /dev/null 2>&1 && echo "SFT_OK $(ls $W/ckpt/${SFT_PATH:-math/sft/update_45} | wc -l) files" || echo SFT_FAIL; }
  du -sh $W/hf_cache | cut -f1 ;;
esac; done
df -h $HOME | tail -1; echo VM_SETUP_DONE
