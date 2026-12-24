#!/bin/bash
# On the TPU VM: serve a model with vllm-torchtpu on ONE chip (a chip can be opened by one process only, so every server and
# every trainer rank gets its own). Usage: serve.sh MODEL_DIR NAME PORT CHIP [max_model_len]; waits until the server answers.
# The first start of a model compiles its graphs (minutes); the caches under ~/work/cache make the next start fast.
# SEQS = concurrent sequences (default 128); RELOAD=1 adds the weight-reload extension (the policy server of an RL run);
# TEXT_ONLY=1 for a text-only model (the judge); HOST=0.0.0.0 to serve other machines of the VPC; EXTRA_ARGS for anything else.
M=${1:?}; N=${2:?}; P=${3:?}; C=${4:?}; L=${5:-16384}; W=$HOME/work; mkdir -p $W/logs $W/cache/xla $W/cache/compile $W/cache/tier2 $W/cache/tier3
HERE=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
curl -s -m 3 localhost:$P/v1/models 2>/dev/null | grep -q "\"$N\"" && { echo "already up :$P"; exit 0; }
MM=(--limit-mm-per-prompt '{"image":0,"video":0}'); [ "${TEXT_ONLY:-0}" = 1 ] && MM=()
EXT=(); [ "${RELOAD:-0}" = 1 ] && EXT=(--worker-extension-cls async_rl.weight_ext.WeightReloader)
# a checkpoint saved without tokenizer files (the SFT and RL checkpoints) is served with the base model's tokenizer
TOK=(); [ -f $M/tokenizer.json ] || TOK=(--tokenizer $(ls -d $W/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/*/ | head -1))
env TPU_VISIBLE_DEVICES=$C TPU_VISIBLE_CHIPS=$C VLLM_PLUGINS=torchtpu VLLM_TARGET_DEVICE=tpu PJRT_DEVICE=TPU TPU_PROCESS_ADDRESSES="" TPU_EVICT_WEIGHTS_PAGE_CACHE=1 \
  TORCH_TPU_INTERNAL_MATERIALIZE_COLLECTIVE_TENSORS=false TORCHINDUCTOR_AUTOGRAD_CACHE=0 VLLM_ENGINE_READY_TIMEOUT_S=3600 VLLM_SERVER_DEV_MODE=1 \
  VLLM_CACHE_ROOT=$W/cache/vllm VLLM_XLA_CACHE_PATH=$W/cache/xla VLLM_TORCH_COMPILE_CACHE_DIR=$W/cache/compile TORCH_TPU_TIER2_COMPILATION_CACHE=$W/cache/tier2 TORCH_TPU_TIER3_COMPILATION_CACHE_ROOT=$W/cache/tier3 \
  HF_HOME=$W/hf_cache PYTHONPATH=$HERE ${EXTRA_ENV:-} \
  setsid nohup $W/venv_serve/bin/vllm serve $M --served-model-name $N --host ${HOST:-127.0.0.1} --port $P --dtype bfloat16 --max-model-len $L \
  --max-num-seqs ${SEQS:-128} --enable-prefix-caching "${MM[@]}" "${EXT[@]}" "${TOK[@]}" ${EXTRA_ARGS:-} > $W/logs/serve_$P.log 2>&1 < /dev/null &
T0=$(date +%s)
for i in $(seq ${WAIT:-720}); do
  curl -s -m 3 localhost:$P/v1/models 2>/dev/null | grep -q "\"$N\"" && { echo "up :$P chip $C ($N) after $(( $(date +%s) - T0 )) s"; exit 0; }
  sleep 5
done
echo "FAILED :$P"; tail -5 $W/logs/serve_$P.log; exit 1
