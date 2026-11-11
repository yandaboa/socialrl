# aiter in the Poly-EPO rollout: diagnosis and open questions

**Status (2026-11-02):** aiter is disabled for the policy, in both the rollout and training attention. The judge server (frozen Qwen3-4B-Instruct, temperature 0, separate process) keeps aiter. Its clusterings agree with the Triton judge as often as two Triton runs agree with each other, and an occasional noisy judgment only perturbs the reward; it does not corrupt training samples. A clean rerun from step 350 is in progress (`polyepo_qwen3_4b_noaiter`, ~100-110 s/step). This note is for whoever wants to fix aiter and get the policy-side speedup back.

## 1. Symptom

The sped-up Poly-EPO run (`polyepo_qwen3_4b`) switched its vLLM rollout to aiter kernels at step 351 (`VLLM_ROCM_USE_AITER=1`). From about step 400 it degraded steadily:

| | Step 350 | Step 600 | Step 850 |
|---|---|---|---|
| Entropy | 135 | 300 | 500+ |
| Mean response length | ~1100 | ~1300 | swings up to 1,900 |
| Train reward | ~0.30 | ~0.23 | 0.17 |
| MATH-500 mean@16 | 0.79 | 0.68 | 0.56 |
| AIME25 pass@16 | 0.31 | 0.17 | 0.085 |

Dr.GRPO ran the same verl/vLLM stack without aiter and did not degrade. The entropy drift started before aiter (75 → 135 between steps 100 and 350), so the method itself may contribute. The steep decline coincides with aiter, though.

## 2. What was ruled out

- **2→4 GPU checkpoint reshard (step 525).** Adam's exp_avg_sq at step 850 (4 GPUs) correlates element-wise with step 525 (2 GPUs) at 0.95-0.996 on all 37 flat params. Shifted alignments score lower on every param, as low as 0.47. Script: `aiter_diag/check_reshard.py`.
- **CUDA graphs.** A Triton rollout with full CUDA graphs is indistinguishable from eager Triton (table below).

## 3. Measurement: sampler vs trainer log-probs

Setup: checkpoint 500, merged to HF format. vLLM samples 64 Polaris prompts × 4 responses at T=1.0 with `logprobs=20`, so it records its own decode-time log-prob for every sampled token. The same tokens are then teacher-forced through the HF training model (bf16, flash-attn Triton backend), and we compare log w = log π_train − log π_sampler per sampled token.

| Rollout config | Tokens | Mean \|log w\| | p99 \|log w\| | \|log w\| > 1 | KL(sampler‖train), sampled tokens | KL, sampler top-20 |
|---|---|---|---|---|---|---|
| Triton, eager (original) | 326k | 0.011 | 0.18 | 0 | 0.00062 | 0.00061 |
| Triton, CUDA graphs | 312k | 0.011 | 0.18 | 0 | 0.00063 | 0.00061 |
| **aiter, eager** | 334k | 0.030 | 0.31 | 7.8e-5 | 0.0028 | 0.0016 |
| **aiter, CUDA graphs** (what training used) | 329k | 0.029 | 0.31 | 6.4e-5 | 0.0026 | 0.0016 |

Further statistics for aiter + CUDA graphs:
- E[(w−1)²] is 0.0046, vs 0.0012 for Triton.
- 166 tokens have |log w| > 0.7, spread over 119 of the 256 samples. Triton has none.
- 152 of those 166 have the trainer below the sampler.

That one-sidedness is partly expected: conditioning on *sampled* tokens favors tokens the sampler overestimates, so not all of it means systematic flattening.

The training-side aiter flash-attention (`VERL_AITER_FA=1`) was **not** measured. The scoring script's monkey-patch did not take effect (the aiter and Triton scores were bit-identical), so its correctness is still unknown.

## 4. The smoking gun: two corrupted distributions

Full list: `aiter_diag/spikes_aiter.json`, sorted by |log w|. The two worst cases are not rounding noise.

**Sample 109, response token 917** (prompt 152 tokens, absolute position 1069), mid-LaTeX:
```
… - nP_1P_2\cd >>> ' Trustees' <<< \cdots P_n\right) \geq
sampler (aiter):  'ots' -0.72  'fty' -4.0  'its' -5.5  'ot' -5.8   sampled ' Trustees' at -12.7
trainer:          'ots'  0.00  'ot' -17.5 'ds' -20.9  'om' -21.0   ' Trustees' at -46.7
```

**Sample 79, response token 324** (prompt 104 tokens, absolute position 428):
```
… \frac{\partial}{ >>> 'كب' <<< مصمصصصصمصصصصمص…   (the response stays gibberish afterwards)
sampler (aiter):  '\' -1.47  ' \' -4.3  '1' -5.2  '2' -5.3   sampled 'كب' at -12.7
trainer:          '\'  0.00  '%' -16.5  '/\' -18.0            'كب' at -42.4
```

In both cases the trainer is certain of the next token (log-prob 0.00). The aiter sampler puts only 23-49% on it and spreads the rest across junk; it is effectively looking at a different, much flatter distribution at that one position. That is what you'd expect if attention for that query attended to wrong or partly garbage KV, or if a normalization step misfired. bf16 rounding cannot do this.

Frequency is about 2 in 330k tokens. Each event can derail a whole response, and that response is then trained on. Token-level importance sampling cannot correct it: w ≈ 10⁻¹⁵ for the corrupted token, and everything after it is conditioned on garbage.

Position check: absolute positions 1069 and 428 are 13 and 12 (mod 16), so they don't sit exactly on the KV block boundaries for vLLM's default block size of 16. Both are in the middle of long, otherwise normal generations.

## 5. Hypotheses, most likely first

1. **aiter attention bug in vLLM's `AiterFlashAttentionBackend` on gfx950 at commit 2ab9f4cd.**
   - vLLM 0.11 selects "Using Flash Attention backend on V1 engine" (aiter MHA) when `VLLM_ROCM_USE_AITER=1`. Decode goes through aiter's paged/varlen kernels.
   - The pinned commit is the one vLLM's ROCm Docker used, which was validated on MI300 (gfx942). CK kernel generation for gfx950 at that commit may be immature.
   - Mechanisms that fit isolated corrupted rows:
     - a split-KV / multi-block reduction race;
     - wrong `cu_seqlens` / block-table handling when one batch mixes requests of very different lengths;
     - a read past the valid KV length into uninitialized blocks.
   - Supporting evidence: the bug appears in eager mode too, so it is in the kernel, not graph capture. The mild systematic excess (KL 4x Triton's) is consistent with lower-precision attention: the aiter FA op test showed ~2.5x Triton's error versus fp32, because the probability matrix is rounded to bf16.
2. **Binding / ABI mismatches introduced by building aiter against torch 2.14 and pybind11 3.**
   - aiter logs `type hints mismatch, override to --> mha_varlen_fwd(...)`, and the same for `rmsnorm2d_fwd` and `rmsnorm2d_fwd_with_add`. Its runtime argument checker is overriding signatures.
   - We patched aiter's arg-checking for pybind11 3.x type names (`aiter_diag/aiter_patches.diff`). If an argument is now silently coerced, for example an int/float scale, `window_size`, or an optional tensor passed as None, some calls could run with wrong parameters.
   - Worth auditing first, because it is cheap to check.
3. **aiter RMSNorm (`rmsnorm2d_fwd_with_add`, fused residual add).**
   - An in-place residual bug that triggers only for certain token counts or offsets would also produce isolated bad rows.
   - Less likely than attention, since RMSNorm unit tests matched fp32. Isolate it anyway (step 2 below).
4. **Batch-composition dependence.**
   - The corrupted token may depend on which other sequences shared the decode batch, for example a row-index or tile-boundary bug.
   - If so, replaying the request alone will not reproduce it, and replaying the full 256-request batch with the same seed will.

## 6. How to bisect (everything is on the node)

Prerequisites:
- Files: scripts in `/root/work/run/` (`merge.py`, `gen.py`, `score.py`, `spikes.py`, `iso.sh`); data in `/root/work/diag/` (`hf500/` merged checkpoint, `gen_*.pkl` samples).
- Environment: `source /root/work/env.sh`. For aiter, also `source /root/work/aiter_build/aiter_env.sh`. Run Python from `/root/work/run`.

Steps:
1. **Reproduce** (about 4 min sampling, then about 10 min scoring on one GPU):
   ```
   EAGER=1 VLLM_ROCM_USE_AITER=1 python gen.py /root/work/diag/hf500 /tmp/a.pkl
   python spikes.py /root/work/diag/hf500 /tmp/a.pkl /tmp/a.json
   ```
2. **Attention vs norm:**
   - Repeat step 1 with `VLLM_ROCM_USE_AITER_MHA=0` (RMSNorm only).
   - Then with `VLLM_ROCM_USE_AITER_RMSNORM=0` (attention only).
   - Whichever keeps the `|log w| > 1` tokens is the culprit.
3. **Single-position replay:**
   - Feed sample 79's prompt plus its first 324 response tokens to vLLM with `prompt_logprobs=20`.
   - Compare against the HF logits at that position.
   - Do it alone, then inside the original 256-request batch with seed 1234, to test batch dependence.
4. **Kernel unit test:**
   - Call aiter's paged decode attention directly with a KV cache of ~1,000-2,000 tokens, under mixed sequence lengths in one batch, many times.
   - Diff against a float32 reference to find sporadic wrong rows.
5. **Try a newer aiter commit that officially supports gfx950,** with the matching vLLM. Re-run steps 1-2 before trusting it.

## 7. Re-enabling criteria

Only turn aiter back on for the policy rollout or for training if both hold:
- Zero tokens with |log w| > 1 over at least 300k sampled tokens.
- Sampler-vs-trainer KL within about 1.5x of the Triton baseline (≤ 0.001).

The judge server (temperature 0, frozen model) is lower risk, but it is off in the rerun too, to be safe.

Expected gain if fixed: about 10-15% faster rollout, about 20% faster update and log-probs, and roughly 1.5x faster judge prefill. On the 4-GPU recipe that is about 71 s vs about 80-85 s per step.

## 8. Mitigation independent of aiter

Even the Triton stack has a small sampler/trainer gap (KL about 0.0006). verl can return rollout log-probs (`calculate_log_probs=True`). Adding token-level truncated importance sampling (weight min(π_train/π_sampler, C), with C ≈ 2) to the policy loss would correct that gap at a negligible variance cost (E[(w−1)²] ≈ 0.001). It is a guard rail, not a fix for corrupted kernels.
