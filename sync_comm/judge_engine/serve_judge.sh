#!/bin/bash
# Qwen3.8-27B clustering judge tuned for bursty, prefill-heavy load (1024 calls of ~10.6k in / ~270 out arriving in ~30 s).
# One vLLM endpoint, one engine per GPU (data parallel, TP=1): a 27B model in FP8 is 28 GB, so every GPU with >=80 GB
# holds its own copy and no prefill FLOPs are spent on tensor-parallel all-reduces. vLLM's DP front end balances by
# outstanding load, so the trainer just points JUDGE_URL at http://HOST:$PORT/v1 (one URL, no client round-robin).
#
# On MI355X use MODEL=<dir made by make_ptpc.py> (per-channel/per-token FP8): 2.4x the official FP8 checkpoint, see README.
# env: NGPU (default: all visible) PORT (8100) MODEL (Qwen/Qwen3.8-27B-FP8) MTP (2; 0 = off) CHUNK (16384) MAXLEN (37888)
#      MAXSEQS (256) UTIL (0.92) ROCM (auto) EXTRA (extra vllm args)
set -euo pipefail
NGPU=${NGPU:-$( (nvidia-smi -L 2>/dev/null || rocm-smi --showid 2>/dev/null | grep -o 'GPU\[[0-9]*\]' | sort -u) | grep -c . )}
PORT=${PORT:-8100}
MODEL=${MODEL:-Qwen/Qwen3.8-27B-FP8}
MTP=${MTP:-2}
CHUNK=${CHUNK:-16384}      # tokens per scheduler step: 16k keeps the GEMMs saturated; larger mostly slows decodes riding along
MAXSEQS=${MAXSEQS:-256}    # per engine; ~0.5 GB per 11k-token sequence (fp8 KV on 16 layers 0.36 GB + fp32 GDN state on 48 layers 0.15 GB); vLLM caps it by memory anyway
ARGS=(--served-model-name judge --host 0.0.0.0 --port "$PORT"
      --data-parallel-size "$NGPU" --tensor-parallel-size 1
      --limit-mm-per-prompt '{"image":0,"video":0}'  # text-only judge: no vision-encoder memory/profiling
      --max-model-len "${MAXLEN:-37888}"          # judge reads prompts up to 34,816 tokens + rl_judge's 3,072-token output budget
      --kv-cache-dtype fp8
      --enable-prefix-caching                     # the 1,937-token rubric prefix is shared by every team prompt (18%); burst_bench prints the hit rate
      --max-num-batched-tokens "$CHUNK" --max-num-seqs "$MAXSEQS"
      --gpu-memory-utilization "${UTIL:-0.92}"
      --generation-config vllm)                   # don't inherit the checkpoint's sampling defaults; the judge uses temperature 0
# QUANT=ptpc_fp8 with MODEL=Qwen/Qwen3.8-27B (bf16): ROCm-only on-the-fly FP8, per-channel weights x per-token activations,
# which runs on hipBLASLt/aiter's tuned GEMMs instead of the 128x128 block-scaled path the official FP8 checkpoint needs.
[ -n "${QUANT:-}" ] && ARGS+=(--quantization "$QUANT")
[ "$MTP" != 0 ] && ARGS+=(--speculative-config "{\"method\":\"mtp\",\"num_speculative_tokens\":$MTP}")

ROCM=${ROCM:-$(command -v rocm-smi >/dev/null && echo 1 || echo 0)}
if [ "$ROCM" = 1 ]; then  # MI300/MI355: aiter + the unified attention backend (1.39x decode on mi355x-4; MTP only pays off on it)
  export VLLM_ROCM_USE_AITER=1
  ARGS+=(--attention-backend ROCM_AITER_UNIFIED_ATTN)
  # vLLM 0.32 nightly: the compile passes that fuse RMSNorm / SiLU-mul with per-token FP8 quant produce garbage for this
  # model ("ar ar ar ..."), measured 2026-11-15 on MI355X. Keep them off unless FUSE=1.
  [ "${FUSE:-0}" = 1 ] || ARGS+=(--compilation-config '{"pass_config":{"fuse_norm_quant":false,"fuse_act_quant":false}}')
fi
# shellcheck disable=SC2086
exec vllm serve "$MODEL" "${ARGS[@]}" ${EXTRA:-}
