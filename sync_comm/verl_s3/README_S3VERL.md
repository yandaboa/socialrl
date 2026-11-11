# s³ (coord_min) Poly-EPO RL on verl 0.9.1 — Qwen3.5-4B on mi355x-4 (4x MI355X)

## Layout
- `s3_agent_loop.py` — verl agent loop. The first sample of each `uid` runs the whole 8-agent team
  (`async_rl/s3_rollout.py`, same harness as the evals); every member gets its Poly-EPO advantage as `reward_score`
  as soon as its team is judged (streamed judging). Trainer runs `adv_estimator=grpo`, `norm_adv_by_std_in_grpo=False`
  (Poly-EPO advantages already have zero team mean).
- `run_verl_s3.sh` — launcher (judge replicas + `verl.trainer.main_ppo`). Same optimisation as `async_rl/run_rl_pod.sh`.
- `prep_data.py` — Polaris-53K train / first 100 MATH-500 val parquet. `summarize.py OUT` — per-step team metrics + timings.
- `bench_actor.py` — single-GPU actor fwd/bwd microbenchmark; `diag_rollout.py` — s³ rollout-time diagnostic vs a vLLM server.
- `patches/` — edits applied to the venv's verl (`/workspace/s3verl/venv`, verl 0.9.1 `--no-deps` on the pod's
  torch 2.12 / vLLM 0.32.1rc1 / transformers 5.19), plus the benchmark helper scripts.

## verl compatibility patches (venv only; the pod's system packages are untouched)
1. `VERL_FORCE_SHM=1` — CUDA-IPC weight transfer fails on this ROCm stack (`hipErrorInvalidValue`); use shared memory
   (bucket 4096 MB: the fp32 embedding is 2.5 GB).
2. `VERL_DROP_TIED_LMHEAD=1` — vLLM 0.32 rejects a bucket holding the tied `lm_head` without `embed_tokens`; skip it.
3. Qwen3.5 decoder layer: transformers 5.19 renamed `layer_type` → `block_type`.
4. GatedDeltaNet kernels are module functions in transformers 5.19; bind FLA's varlen `chunk_gated_delta_rule`.
5. `VERL_FLA_CONV=1` — FLA varlen causal conv1d instead of one MIOpen depthwise conv per packed sequence.
Also `TransferQueue` had to be installed (verl 0.9.1 imports it unconditionally).

## Speedups (Nov 8 overnight)
Baseline = first verl run (`/workspace/ckpt/s3verl`, 20 steps): ~390 s/step (gen ~245, old-logprob ~29, update ~107).

| change | where | effect |
|---|---|---|
| FLA varlen short conv | actor | fwd+bwd 32k tok 2.73 → 1.86 s (1.47x); fwd 0.70 → 0.45 s |
| fused linear+logprob (`use_fused_kernels`, triton) | actor | peak mem 160 → 32 GB at 32k tok (same speed) |
| 64k-token micro-batches | actor | fewer FSDP gathers |
| judge: 4B judge, max-num-seqs 256, 64k batched, aiter attention; replicas | judge | last-team judge 50–135 s → ~18 s |
| **streamed pieces** (`S3_STREAM=1`) | rollout | a 1024-token piece boundary only ends the request when a notification is pending; vLLM caches Qwen3.5's GDN state only at prefill, so every resubmission re-prefilled all text generated since the last prefill (~1M tokens per 128 agents) |
| **aiter + `ROCM_AITER_UNIFIED_ATTN`** | rollout | decode TPOT at 128 concurrent 11.0 → 7.9 ms (default ROCM_ATTN backend was the bottleneck; aiter alone with ROCM_ATTN did nothing) |
| **MTP speculative decoding, 2 drafts** | rollout | +17–25% (acceptance length ~1.85 on math). Only a win with the aiter unified backend (with ROCM_ATTN the 2-token verify step falls back to Triton attention and is slower). Sampling stays exact (rejection sampling); drafter head is not trained, acceptance may decay slowly. Needs `load_format=auto` so the MTP head has real weights. |
| 16k prefill chunk | rollout | ~5% (final-answer burst) |

16-team (128 agents) rollout on one GPU (`diag_rollout.py`): 153 s → 141 (stream) → 87 (+aiter unified) → 65 s (+MTP2, 16k).
Plain single-shot generation of the same agents (no protocol, old backend): 83 s.

End-to-end, all speedups (`/workspace/ckpt/s3verl_fast3`, 6 clean steps): **156–187 s/step, ~165 typical**
(gen 91–107, old-logprob 12–17, update 48–63, weight sync ~6); rollout-vs-actor prob diff unchanged (mean 0.003,
corr 0.9997); MTP acceptance 0.76 per draft token, stable/slightly rising over 6 steps (no drafter drift yet).
Step-6 eval sane (MATH-500 acc 0.949, clusters 1.23).

Where the remaining generation time goes (instrumented, `s3verl_fast4`): median team ~60 s, slowest ~95 s. The slowest
team = one agent decoding its full 6144-token allowance (~75–84 s at ~12 ms/token with 128 agents per GPU) + its
final-answer turn. Early final answers for spent agents (`S3_EARLY_FINAL=1`, semantically identical) remove the
post-quiet final phase but not that agent's own final turn, so they are neutral on step time; kept on.

Tried and dropped at this stage: single judge on GPU 0 + `torch.compile` actor (worse: gen ~146 s), judge prefill
chunk 8k (judge latency spikes, no rollout gain).

Remaining options that change the algorithm/setup (not applied): use vLLM rollout log-probs as old log-probs
(verl `rollout_correction.bypass_mode`, saves ~13 s/step; rollout/actor prob diff is 0.003); lower the 6144-token
allowance (the critical path is one agent decoding the whole allowance).
Per-token generation throughput ≈ repro (≈25k vs 27k tok/s over 4 GPUs); a step is still ~1.7–1.9x the repro's
~95 s because it carries ~2.5x the tokens (512 agents x ~6k vs 1024 x ~1.4k).

Things that did not help: aiter FA in the actor (attention is 1/4 of layers), hipBLAS vs hipBLASLt, no grad
checkpointing (slower at 249 GB), more concurrency per GPU (throughput saturates ~13k tok/s), MTP with 3 drafts,
`--stream-interval 16`, keeping decode-time mamba states in vLLM's align cache (they are never written).

## Trainer memory/communication experiments (Nov 8, after the overnight work)
Trainer throughput per GPU (3.5M tokens/step, ~885k per GPU): full-shard + grad checkpointing + 64k micro-batches
runs at ~17.7k tok/s end-to-end = the single-GPU microbenchmark (17.8k) — FSDP overhead is negligible.
- no grad checkpointing, 16k micro-batches (bench 20.3k tok/s, 134 GB): end-to-end update 57–71 s (FULL_SHARD: 4x more
  param all-gathers) and 51–58 s with `FSDP_STRATEGY=NO_SHARD NOSYNC=True` (replicated params/grads/Adam, 202 GB
  reserved) — no gain: 6–14k-token sequences under a 16k cap leave micro-batches underfilled (~17.4k tok/s).
- Context parallelism (Ulysses) would not help: sequences fit, trainer is compute-bound, CP only adds communication.
Defaults left at FULL_SHARD + checkpointing + 64k. Knobs: `GRAD_CKPT`, `ACTOR_MAX_TOK`, `RESHARD`, `PREFETCH`, `NOSYNC`,
`FSDP_STRATEGY=NO_SHARD` (patch 06).
