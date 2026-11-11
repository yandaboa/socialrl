| run | date | change | steps | s/step (core / wall) | tokens/step | rollout | old log-prob | update | e2e | e2e wall | logged actor |
|---|---|---|---|---|---|---|---|---|---|---|---|
| repro · Poly-EPO, Qwen3-4B-Base, no aiter | 2026-11-02 | baseline repro (verl fork, 1024 gens/step, ~1.4k tok) | 351-850 | 87 / 94 | 1.42M | 2.6% | 20.2% | 14.6% | 7.5% | 6.9% | 0.0% |
| repro · Poly-EPO, Qwen3-4B-Base, aiter | 2026-10-30 | repro with aiter attention in the trainer | 526-850 | 74 / 82 | 1.40M | 2.9% | 25.5% | 17.9% | 8.8% | 7.9% | 0.0% |
| s3verl 1-20 | 2026-11-08 | first verl port of the s3 harness (one request per 1024-token piece, 1 judge, FSDP 32k) | 1-20 | 385 / 400 | 3.07M | 1.3% | 10.9% | 8.8% | 4.1% | 3.9% | 8.8% |
| s3verl_fast | 2026-11-08 | + streamed pieces, aiter unified attn, MTP x2, 4 judge replicas, fla conv, fused log-prob, 64k micro-batches | 1-5 | 182 / 201 | 3.34M | 3.4% | 24.4% | 17.4% | 9.4% | 8.4% | 17.6% |
| s3verl_fast2 | 2026-11-08 | variant: single judge on GPU0 + torch.compile actor (slower) | 1-4 | 224 / 252 | 3.42M | 2.4% | 25.1% | 18.4% | 7.8% | 6.9% | 18.6% |
| s3verl_fast3 | 2026-11-08 | fast recipe, clean rerun (orphan processes removed) | 1-6 | 174 / 189 | 3.33M | 3.5% | 25.2% | 18.5% | 9.8% | 8.9% | 18.8% |
| s3verl_fast5 | 2026-11-08 | + early final answers for spent agents, judge prefill chunk 8k | 1-4 | 183 / 206 | 3.37M | 3.3% | 25.1% | 18.3% | 9.4% | 8.3% | 18.5% |
| s3verl_fast6 | 2026-11-09 | variant: no grad checkpointing, 16k micro-batches | 1-4 | 184 / 207 | 3.38M | 3.5% | 24.1% | 16.8% | 9.3% | 8.3% | 17.0% |
| s3verl_fast7 | 2026-11-09 | variant: FSDP NO_SHARD + no_sync, no grad checkpointing, 16k | 1-4 | 182 / 207 | 3.55M | 3.5% | 26.4% | 20.4% | 10.0% | 8.8% | 20.7% |
| s3verl 21-260 | 2026-11-10 | fast recipe + vLLM kept resident (free_cache_engine=False), resumed from step 20 | 21-260 | 154 / 164 | 2.77M | 3.1% | 26.1% | 18.3% | 9.1% | 8.6% | 18.6% |
| ab_A 262-264 | 2026-11-11 | A/B baseline from step-260 checkpoint | 262-264 | 150 / 150 | 2.72M | 3.0% | 27.1% | 19.0% | 9.1% | 9.1% | 19.1% |
| ab_B 262-264 | 2026-11-11 | + early old log-probs during generation, pinned weight push | 262-264 | 146 / 146 | 2.78M | 2.9% | 18.9% | 19.0% | 9.6% | 9.6% | 19.2% |
| mode colocate_async 262-265 | 2026-11-11 | MODE=colocate_async: 2 batches in flight, train on the first 64 finished teams, partial rollouts | 262-265 | 134 / 134 | 2.85M | 4.2% | 23.3% | 18.9% | 10.8% | 10.8% | 19.1% |
| mode separate_async 2+2, 2-5 | 2026-11-11 | MODE=separate_async: 2 training + 2 rollout GPUs, hostshm weight sync (from the step-260 HF export) | 2-5 | 137 / 137 | 2.80M | – | 19.5% | 16.7% | 10.3% | 10.3% | 16.9% |
