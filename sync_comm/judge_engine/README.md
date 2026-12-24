# Qwen3.8-27B judge engine (bursty, prefill-heavy)

Workload: 1024 clustering-judge calls per RL step, arriving over ~30 s at the tail of rollouts; thinking off.
Measured on the 1,280 teams of the base-model run (Qwen3.8 tokenizer, exact rl_judge prompt): **input mean 10.6k,
p90 12.4k, max 19.9k tokens; first 1,937 tokens (the rubric) identical across teams**; output ~284 tokens.
Prefill is ~97% of the FLOPs (~50 GFLOP/token, 24B non-embedding params; only 16/64 layers are full attention).

## Measured on 4x MI355X (mi355x-4b, vLLM 0.32.1rc1.dev36 nightly, aiter 0.1.25, 2026-11-15)

Burst = 1024 real judge calls (json_schema output, temperature 0). "wait" = last answer minus last arrival, the time
the trainer blocks. One engine per GPU (DP=4, TP=1), FP8 KV, prefix caching, MTP 2 drafts (acceptance 0.85).

| weights | wait, 30 s ramp | wait, all at once | input tok/s (4 GPUs) |
|---|---|---|---|
| `Qwen/Qwen3.8-27B-FP8` (official, 128x128 block scales) | 190 s | 197 s | 55k |
| **PTPC FP8** (`make_ptpc.py`, fusion passes off) | **78 s** | **98 s** | **110k** |

Judge agreement, PTPC vs official FP8: identical cluster partition on 78.5-79.6% of teams; the same config run twice
(different batching, temp 0) agrees with itself on 82-84%, so the quantization change is close to the noise floor.

### Why the official FP8 checkpoint is slow on MI355X (single-GPU prefill profiles, `profile_prefill.py`)
| weights / path | prefill tok/s/GPU | where the time goes |
|---|---|---|
| official FP8, 128x128 blocks | 14.2k | 79% aiter **Triton** `_gemm_a8w8_blockscale` (vLLM picks it because aiter ships a "tuned" Triton config for these shapes), 9% activation group-quant |
| bf16 (hipBLASLt) | 21.8k | 77% GEMM; ~44% of bf16 peak. 32k chunks: no change |
| MXFP4 (`RedHatAI/Qwen3.8-27B-MXFP4`) | 24.4k | 72% Triton `gemm_afp4wfp4`; forcing the asm a4w4 kernel fails (scale layout assert) |
| bf16 + online per-tensor FP8 (`--quantization fp8`) | 31.0k | hipBLASLt FP8, but **crashes in serving**: `HIPBLAS_STATUS_INTERNAL_ERROR` on down_proj (5120x17408) at M~1000 |
| **PTPC FP8** (per-channel weights, per-token activations) | ~34k* | hipBLASLt row-wise FP8 GEMM 63%, GDN 12%, attention 6% |

\* measured with the fusion passes on, which turned out to give wrong outputs; the served number above is with them off.
Gated DeltaNet (48/64 layers) costs only 5-12% of prefill; it is not the bottleneck.

### Gotchas found
* **Fusion bug**: with `fuse_norm_quant` on (vLLM default under torch.compile), per-token FP8 produces garbage
  ("ar ar ar ..."); turning off that one pass is enough (`fuse_act_quant` alone is fine). Qwen3.5/3.8 uses
  `GemmaRMSNorm` (scales by 1 + weight), and the ROCm RMSNorm+quant fusion has no Gemma handling, so the fused kernel
  most likely drops the "+1" in every layer (hypothesis from the source, not traced kernel by kernel).
  Re-enabling `fuse_act_quant` gave no speedup (77.6 s vs 78 s ramp wait), so `serve_judge.sh` keeps both off on ROCm.
* A partially-quantized compressed-tensors checkpoint must list the bf16 Linears in `ignore`, or vLLM reads them as FP8.
* With `api_server_count > 1` vLLM disables stats logging; the prefix-cache / MTP numbers in `/metrics` still work.

## Run
```bash
# on the GPU box
python make_ptpc.py <Qwen/Qwen3.8-27B snapshot dir> /workspace/models/Qwen3.8-27B-FP8-PTPC     # ~3 min, 30 GB
NGPU=4 PORT=8100 MODEL=/workspace/models/Qwen3.8-27B-FP8-PTPC bash serve_judge.sh            # ~3 min startup
# S3_JUDGE_MAX_CHARS=8000 reproduces the numbers above; without it the judge gets the full solutions, as in training now
S3_JUDGE_MAX_CHARS=8000 python burst_bench.py http://HOST:8100/v1 ../results/s3base_who/samples --n 1024 --window 30 --arrival ramp --out r.json
# trainer: export JUDGE_URL=http://HOST:8100/v1   (single URL; DP balancing is server-side)
```

## Hosted endpoint (pod yanda-q38-judge, 4x MI355X, since 2026-11-16)
`https://yanda-q38-judge-mwiuhms7.run.openrelay.inc/v1`, model name `judge`, context 37,888 tokens (reads prompts up to ~34.8k with a 3,072-token answer; tested 33.9k and 35.0k), private (`Authorization: Bearer <org API
key>`). Verified there: 1024/1024 ok, 77.9 s wait on the 30 s ramp, 97.3 s all-at-once (same as mi355x-4b).
On the pod: `cd /workspace/judge_q38 && ./serve_forever.sh start|stop|status` (restarts vLLM if it exits; rerun
`start` after a container restart). In rl_judge / s3_agent_loop the OpenAI client needs that key as `api_key`.

## Remaining levers (not yet tried)
* More GPUs: work is ~95 GPU-seconds of prefill per burst at ~27k effective tok/s/GPU; 8 GPUs ~ 20 s wait.
* Shorter judge view (`MAX_CHARS` in rl_judge.py): compute is linear in it.
* Re-enable just one of the two fusion passes (find which is broken), tune hipBLASLt for these shapes, or a working
  MXFP4 asm path (2x FP8 peak) once vLLM/aiter wire the scale layout for compressed-tensors MXFP4.
