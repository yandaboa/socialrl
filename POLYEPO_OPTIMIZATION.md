# Optimizing Poly-EPO training throughput

## 0. Overnight results (2026-10-30): what was implemented and what it bought

> **Update 2026-11-02:** aiter turned out to be unsafe for the policy. It occasionally produces corrupted next-token distributions in the rollout, and its sampler/trainer KL is about 4x Triton's. The aiter-based run degraded from about step 400. See `AITER_ROLLOUT_BUG.md`. aiter is now off everywhere. Poly-EPO is being rerun from step 350 (`polyepo_qwen3_4b_noaiter`) with everything else below: 4 GPUs, CUDA graphs, streaming judge with deferred collection, and checkpoint resharding. The aiter rows below are kept as a record of what was measured.

Poly-EPO now trains from `/root/work/polyepo_fast` (a copy of the repo with the changes below; the original `/root/work/polyepo` is untouched and still runs Dr.GRPO). Every change keeps the algorithm and hyperparameters identical; the only numerical differences are bf16-level kernel differences (same class as batch-order nondeterminism).

| Config (2 GPUs, steps 351-354, mean response ~1400 tok) | gen + judge | old log-prob | update | **step** |
|---|---|---|---|---|
| Before (eager rollout, serial judge on Triton) | 67 + 77 s | 14 s | 60 s | **210-225 s** |
| + streaming judge, CUDA-graph rollout and judges | 113-133 s | 14 s | 62 s | 192-220 s |
| + judge `max_tokens` 2048, aiter kernels in judge and rollout | 81-95 s | 13-15 s | 58-64 s | 154-175 s |
| + aiter flash-attention in FSDP training | 81-87 s | 11 s | 48-49 s | **141-149 s** |

What each piece is:

1. **Streaming judge** (`verl/trainer/ppo/stream_judge.py`, hook in `vllm_rollout_spmd.py`, `POLYEPO_STREAM_JUDGE=1`). The rollout worker steps the vLLM engine itself and sends the clustering call for a prompt as soon as all 8 of its samples have finished. It sends the same request the driver would have sent (same prompt function, decoded text, sampling params and failure fallback). The cluster ids come back in `non_tensor_batch["judge_clusters"]`, and `compute_polyepo_advantage` uses them instead of calling the judge again. The judge phase on the driver fell from 63-80 s to 0.4 s; the judge now finishes 6-10 s after the last rollout sample.
2. **Judge runaway fix** (`JUDGE_MAX_TOKENS=2048`). About 1% of judge calls degenerate into endless whitespace inside the JSON (the schema allows it) until the 4096-token cap. Those calls failed anyway and fell back to "all distinct", but each one held the step for 40-150 s. Every valid judge output observed is under 2000 tokens (632/640 under 1000), so no successful judgment changes.
3. **aiter kernels** (`/root/work/aiter_build`, pinned commit 2ab9f4cd built for gfx950 + ROCm 10.1 / torch 2.14; `JUDGE_AITER=1`, `ROLLOUT_AITER=1`). Prefill is ~1.5x faster, and the judge is mostly prefill (~13.5k prompt tokens per call). Judge clustering agreement with the baseline kernels (67-70% identical partitions) is in the same range as two runs of the baseline kernels (70-84%).
4. **aiter flash-attention for training** (`verl/models/transformers/aiter_fa.py`, `VERL_AITER_FA=1`). Attention fwd+bwd is 1.5x faster and forward-only 3x faster than the Triton flash-attn backend. aiter's varlen backward crashed until a one-line fix in `aiter/ops/mha.py` (the forward has to keep the LSE when grad is enabled). Gradient error versus fp32 is ~0.7% relative (bf16 level).

Tried and rejected (measured):
- **Fused log-prob kernels** (verl `use_fused_kernels`, torch backend): 21 GB less memory but 5-10% slower.
- **Larger token caps** (64k): no speedup.
- **No gradient checkpointing** (8k micro-batches): out of memory on 2 GPUs with judges co-located.
- **vLLM ROCm paged-attention backend**: 2.5x slower than Triton on gfx950 (also needed a signature fix).
- **FP8 KV cache for the judge**: changes about half of the clusterings, so it changes the method.
- **CU masking** (`HSA_CU_MASK`): ignored by this runtime.
- **Serial judge with CUDA graphs and more KV**: 63-80 s per step, no better than streaming.
- **Partial rollouts**: not implemented. Cutting generation at 2048 steps would leave ~20% of samples unfinished, touching ~40% of 8-sample groups, which is a large off-policy change. Cutting at 3072 steps saves only ~10 s.

Lessons:
- **Co-located processes:** rollout and judge on the same GPU slow each other's latency-bound decode 2-3x. An idle-vs-busy neighbour swings benchmark numbers by 3x, so only interleaved A/B runs are trustworthy.
- **Judge cost:** the judge is dominated by its own decode over long contexts (~465 output tokens attending over ~13.5k tokens each) and prefill, not by how many calls run at once.

### After Dr.GRPO finished (4 GPUs available)

Dr.GRPO completed 850 steps; its 800 and 850 checkpoints are kept. Poly-EPO was then measured in two layouts, both resumed from checkpoint 525:

| Layout (response ~1150-1200 tok) | gen | log-prob | judge wait | update | **step** |
|---|---|---|---|---|---|
| 2 GPUs train, judges alone on 2 GPUs | 52-57 s | 9 s | (in gen) | 38 s | ~104 s |
| same + judge wait hidden behind log-probs + no grad checkpointing | 47-53 s | 9 s | 0.0 s | 34-37 s | ~95 s |
| **4 GPUs train (DP=4), a judge co-located on each GPU, judge wait hidden** | 39-46 s | 5 s | 0-1.6 s | 19-24 s | **~71 s** |

The DP=4 layout is the one now running. That is ~3x faster per step than before this work (217 s) and leaves ~6 h for steps 545-850. Two more pieces made it possible:

- **Checkpoint resharding** (`fsdp_checkpoint_manager.py`, `_load_resharded_checkpoint`). verl FSDP checkpoints are per world size. When no shard file exists for the current world size, the loader now rebuilds full DTensors and FSDP flat Adam moments from the old shards and re-slices them. After the 2→4 switch, grad norm (0.017-0.025), reward and ppo_kl continued unchanged.
- **Deferred judge collection** (`POLYEPO_JUDGE_DEFER=1`). The rollout returns without waiting for the last judge calls. The trainer fetches the cluster ids via `collect_judge_clusters()` after old log-probs have been computed.

Not adopted: an external hosted judge API would free the GPUs entirely (estimated ~60-70 s/step) but sends rollout data off the node. Validation every 50 steps (~5 min on 4 GPUs) is the largest remaining overhead.

Analysis from the 2026-10-29/30 repro of Poly-EPO (ifdita-hasan/polyepo, verl 0.4 + vLLM 0.11, Qwen3-4B-Base on Polaris-53K) on 4x AMD MI355X. All numbers below are measured on that node unless marked as estimates. Setup details and the live runs are documented on the node in `/root/work/README_REPRO.md` and `/root/work/RESULTS.md`.

## 1. Where a Poly-EPO step spends its time

Paper hyperparameters: 128 prompts x 8 samples, max 1024 prompt / 4096 response tokens, mini-batch 64, T=1.0, set size 4.

| Phase | 2 GPUs (final config) | 4 GPUs (measured once) | What bounds it |
|---|---|---|---|
| Rollout generation (1024 samples) | 60-63 s | 52 s | tail latency of the longest sequences |
| Judge clustering (128 LLM calls, ~1.2M prompt tokens) | 69 s | 61 s | judge prefill throughput + KV-cache queueing |
| Reward scoring (rule-based verifier) | 10 s | 10 s | CPU |
| Old / ref log-probs | 9-15 s | 8 s | FSDP forward |
| Policy update | 38 s | 26 s | FSDP forward+backward |
| **Total** | **~180 s** | **~158 s** | |
| Validation (902 problems x 16 samples) every N steps | ~15 min | ~8 min | same tail-latency issue |

Dr.GRPO (identical loop minus the judge) runs at ~87 s/step on 2 GPUs. So the judge costs Poly-EPO roughly a 2x slowdown, and the rest is shared with any GRPO-style method.

## 2. Rollout: a tail-latency problem, not a bandwidth problem

Measured decode rates for Qwen3-4B on one MI355X (vLLM 0.11, Triton attention backend):

| Batch per GPU | Mode | Steps/s | Aggregate tok/s |
|---|---|---|---|
| 8 seqs | eager | 85 | 0.7k |
| 8 seqs | CUDA graphs | 207 | 1.7k |
| 256 seqs | eager | 69 | 17.7k |
| 256 seqs | CUDA graphs | 77 | 19.7k |

- At small batch, decode is kernel-launch bound (CUDA graphs = 2.4x). At batch 256 it is compute bound at ~75 steps/s. For an 8 GB model that is far below the memory-bandwidth limit of the GPU, so the kernels (Triton attention, hipBLASLt GEMMs) are the limiter, not HBM. Prefill is similarly slow: 16-40k tok/s per GPU.
- Realistic rollouts have median length ~800 tokens, p90 ~2300, but a few hit 4096. The step lasts as long as the longest sequence, so most of the wall time is spent decoding a handful of stragglers at the small-batch rate.
- Consequence: adding GPUs helps sub-linearly. 1024 samples on one GPU: 73 s; 512/GPU (2 GPUs): 49 s; 256/GPU (4 GPUs): 33 s. Two concurrent 2-GPU experiments therefore get more total work done than one 4-GPU experiment.
- CUDA graphs helped the standalone tail (45 s -> 33 s at 256/GPU) but showed no gain inside verl on a shared GPU, and cost memory; they are off in the current runs. n-gram speculative decoding was far slower on this stack.

### Levers, roughly in order of payoff

1. **Partial rollout / straggler cutoff with continuation (biggest win, no hyperparameter change if done right).** Stop generation once, say, 95% of samples have finished, carry the unfinished sequences into the next step's rollout batch (newer verl versions support partial rollouts / async rollout for exactly this). Expected: rollout 60 s -> ~25 s. Requires upgrading or back-porting verl's async/partial-rollout trainer, which this fork's custom `ray_trainer.py` does not have.
2. **Overlap rollout with the judge.** Today the GPUs sit idle for 69 s while the driver waits for the judge. Pipelining step t's judge calls with step t+1's generation (or at least starting judge calls per prompt as soon as that prompt's 8 samples finish) would hide most of the judge cost. The judge client already is async; the hook point is `compute_polyepo_advantage` in `verl/trainer/ppo/core_algos.py`, which currently runs after the whole batch is generated.
3. **Faster kernels.** AMD's aiter kernels (not the PyPI package of the same name) typically give 1.5-3x on gfx950 prefill/decode; vLLM supports them via `VLLM_ROCM_USE_AITER=1`. Needs a source build against ROCm 10.1 / torch 2.14; estimate half a day with risk. Benefits rollout, validation, and the judge together.
4. **Validation cost.** Run validation every 50-100 steps instead of 20, and/or evaluate checkpoints offline on a separate GPU so training never blocks. Offline eval also lets you sample 64-128 per problem for the pass@k curves the paper cares about.
5. **Response-length cap (changes the experiment).** 2048 instead of 4096 roughly halves rollout, update, and judge time. Only acceptable as an ablation.

## 3. Judge: prefill-bound and queue-bound

Measured with Qwen3-4B-Instruct-2507 (the paper's judge) on one MI355X, 128 real-length calls (~0.8-1.2M prompt tokens, ~60k output tokens):

| Config | Time |
|---|---|
| 1 replica, 0.3 GPU memory, concurrency 32 | 59 s |
| 1 replica, 0.3 GPU memory, concurrency 128 | 21 s |
| same with CUDA graphs | 21 s (no gain) |
| same without JSON-schema constraint | 22 s (no cost from structured output) |
| In training: 2 replicas on the training GPUs, 0.25 memory | 69 s |

- Throughput is set by prefill (~40k tok/s per replica) and by KV-cache capacity: with 0.25 of a GPU the cache fills (99.8% utilisation observed) and requests queue. Concurrency and KV room matter far more than decode speed.
- Qwen3-8B (first attempt) was ~2x slower than 4B-Instruct; the paper's 4B judge is the right choice.
- Failure rate of the JSON output is ~0.5% with the schema constraint (falls back to "all distinct", as in the original code).

### Levers

1. **Dedicated judge GPU(s).** With 4 replicas on idle GPUs the phase measured ~25 s for the same work; in the current 2-run layout the judge shares GPUs with a training engine that reserves 40% of memory. When Dr.GRPO finishes, move Poly-EPO to 4 GPUs with one replica per GPU.
2. **Rebalance memory:** rollout engine 0.30 instead of 0.40, judge 0.35 instead of 0.25 (planned at the next checkpoint).
3. **Shorten judge input without changing semantics.** The 1.5k-token system prompt is shared and already prefix-cached. The 8 responses are unique, so the only way to cut prefill is to truncate responses or send fewer of them, both of which change the method.
4. **Batch across steps / async judge** (see rollout lever 2): same wall-clock gain from a different angle.
5. **Smaller judge (1.7B) or prompt-length-aware routing**: deviates from the paper; only for ablations.

## 4. Policy update and log-probs

- `use_dynamic_bsz=True` with token caps (24k tokens/GPU for the update, 32k for log-probs) replaced `micro_batch_size=1` and cut update time ~5x. This changes nothing mathematically (same mini-batch).
- Memory headroom on 288 GB GPUs is the constraint when a judge replica shares the GPU: caps of 49k/98k tokens peaked at 265 GB and risked OOM; 24k/32k peak ~150 GB.
- Remaining levers: Liger / fused cross-entropy (verl `use_fused_kernels`) to avoid materialising the 151k-vocab logits for 32k tokens; raising the token caps once the judge lives elsewhere. Expected gain ~20-30% of the update+logprob phases, i.e. ~10 s/step.

## 5. Algorithmic observations relevant to wall-clock

- Poly-EPO's set-level advantages are ~10-20x smaller in magnitude than GRPO's (grad norm 0.015 vs 0.3 at the same lr 1e-6). The paper notes the scale constant "can be absorbed into the learning rate" but keeps lr equal; empirically Poly-EPO moves much more slowly per step (MATH-500 mean@16 0.67 vs 0.78 at step 200). If the goal is "same accuracy in fewer steps" rather than strict fidelity, scaling the Poly-EPO advantages (or lr) is the single biggest lever and worth an ablation.
- Poly-EPO keeps entropy ~100 vs ~5 for Dr.GRPO, so its responses stay longer and more varied; that is the point of the method but it also keeps the rollout tail (and judge input) large throughout training, whereas Dr.GRPO's responses shrink to ~850 tokens and its steps get faster over time.

## 6. Recommended plan

| Step | Expected Poly-EPO step time | Effort |
|---|---|---|
| Current (2 GPUs, judges co-located) | ~180 s | done |
| Memory rebalance (judge 0.35 / rollout 0.30) | ~150 s | minutes, at next checkpoint |
| Poly-EPO on 4 GPUs + 4 judge replicas (after Dr.GRPO finishes) | ~110 s | minutes |
| Async judge overlapped with generation | ~70 s | 1-2 days of trainer changes |
| Partial rollouts (straggler continuation) | ~50 s | verl upgrade / back-port, 1-2 days |
| aiter kernels | multiply the above by ~0.6 | half a day, uncertain |

With the first three, 850 steps takes ~26 h on this node instead of ~45 h; with all of them, under 12 h.
