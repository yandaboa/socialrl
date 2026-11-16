# Qwen3.8-27B judge engine (bursty, prefill-heavy)

Workload: 1024 clustering-judge calls per RL step, arriving over ~30 s at the tail of rollouts; thinking off.
Measured on the 1,280 teams of the base-model run (Qwen3.8 tokenizer, exact rl_judge prompt): **input mean 10.6k,
p90 12.4k, max 19.9k tokens; first 1,937 tokens (the rubric) identical across teams**; output ~270 tokens.

## Why the engine looks like this
* **Prefill is ~97% of the FLOPs.** Uncached prefill per burst ≈ 1024 × 8.7k ≈ 8.9M tokens × ~50 GFLOP/token (24B
  non-embedding params; attention is small because only 16/64 layers are full attention) ≈ **0.45 EFLOP**. Decode is
  280k tokens, cheap at this batch. So: maximise prefill FLOP/s, then shorten the decode tail.
* **FP8 weights** (`Qwen/Qwen3.8-27B-FP8`, official block-wise e4m3): 2× bf16 GEMM rate, 28 GB per copy.
* **DP = #GPUs, TP = 1**, one endpoint (`--data-parallel-size`): no all-reduce cost on prefill; vLLM balances by load.
* **Prefix caching**: skips the rubric, which is 18% of every prompt. `burst_bench.py` prints the hit rate; check it,
  because hybrid GDN models only reuse cache at block boundaries.
* **fp8 KV cache**: one 11k-token sequence holds ~0.36 GB of KV (16 layers) plus 0.15 GB of fp32 GDN state, so 200+
  sequences fit per 180–288 GB GPU. Halving KV size also roughly halves the decode-tail attention reads.
* **MTP (2 draft tokens)**: the decode tail after the last prefill (~270 steps at batch ~100+, long contexts) is the
  part the trainer waits on. JSON output drafts well. On ROCm it only helps with the aiter unified attention backend.
* **Chunk of 16k tokens per step**: saturates the GEMMs. Larger chunks slow the decodes that ride along in each step.

## Sizing (estimates, to confirm with burst_bench)
Dense peaks: MI355X FP8 5.0 PF / MXFP4 10 PF; B200 FP8 4.5 PF / FP4 9 PF. (An earlier version of this table used the
MI355X BF16 peak for FP8 and showed it 2.5x slower; that was wrong.)

| GPUs (FP8) | prefill tok/s per GPU (assumed MFU) | 0.45 EFLOP on 8 GPUs | trainer waits after last arrival | $/h (8 GPUs, catalog) |
|---|---|---|---|---|
| B200 / B300 | ~40k (45%) | ~28 s: keeps up with the 30 s arrivals | **~5–10 s** (decode tail) | B200 $50 (spot $20) / B300 $68 (spot $30) |
| **MI355X** | ~35k (35%) if the GEMMs hit tuned kernels; ~15k if not | ~30 s (~70 s if not) | **~5–15 s** (~40 s if not) | $50 |

MI355X risks, in order (measure, don't assume): (1) the official FP8 checkpoint is 128x128 block-scaled, a GEMM layout
that is far better tuned on NVIDIA; A/B against `MODEL=Qwen/Qwen3.8-27B QUANT=ptpc_fp8`; (2) 48/64 layers are Gated
DeltaNet, whose chunked kernels are Triton code written for NVIDIA; few FLOPs, but possibly a big share of the time
on ROCm; (3) MXFP4 (`RedHatAI/Qwen3.8-27B-MXFP4`, W4A4) is the 2x lever, if vLLM uses the native gfx950 path rather
than emulation; check the judge agreement too.
| H100 | ~10k (50%) | ~110 s | ~80 s; needs ~32 GPUs for ~10 s | $21 |
| A100 (bf16, no FP8) | ~3.5k | ~5 min on 8 GPUs | not viable | |

Further levers, biggest first: **NVFP4 on Blackwell** (`Inferact/Qwen3.8-27B-NVFP4`, ~1.6–2× prefill; check agreement
with FP8 on judge_bench first); **shorter judge view** (`MAX_CHARS`, compute is linear in it); dropping
`chain_of_thought` from the schema (shrinks the decode tail but changes the judge).

## Run
```bash
# on the GPU box (vLLM >= 0.19 with Qwen3.5 support; same arch as Qwen3.6-27B)
NGPU=8 PORT=8100 bash serve_judge.sh                 # MODEL=Inferact/Qwen3.8-27B-NVFP4 for FP4, MTP=0 to compare
# from anywhere that can reach it
python burst_bench.py http://HOST:8100/v1 ../results/s3base_who/samples --n 1024 --window 30 --arrival ramp
# trainer: export JUDGE_URL=http://HOST:8100/v1   (single URL; DP balancing is server-side)
```
Tune with the bench: `CHUNK` 8192/16384/32768, `MTP` 0/2/3, `--arrival once` for the worst case. The number that
matters is `drain_after_last_arrival_s`.
