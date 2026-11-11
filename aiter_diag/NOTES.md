# aiter + vLLM 0.11 on MI355X (gfx950, ROCm 10.1 pip SDK, torch 2.14) -- 2026-10-30

Status: WORKS. aiter commit 2ab9f4cd (vLLM 0.11 docker pin) runs JIT-compiled from the source tree.
No pip install anywhere; polyepo_env untouched.

## Location / usage
- Source tree (used directly via PYTHONPATH, "develop mode"): /root/work/aiter_build/aiter  (git 2ab9f4cd534d, CK submodule b01a27ff)
- JIT module cache: /root/work/aiter_build/aiter/aiter/jit/build  (+ *.so in aiter/jit/)
- cpp_itfs (paged-attention) cache: /root/work/aiter_build/cache   (AITER_ROOT_DIR; default would be ~/.aiter)
- Local patches: /root/work/aiter_build/aiter_patches.diff

    source /root/work/env.sh
    source /root/work/aiter_build/aiter_env.sh   # PYTHONPATH, GPU_ARCHS=gfx950, MAX_JOBS=32, AITER_ROOT_DIR
    export VLLM_ROCM_USE_AITER=1                 # sub-flags default on: MHA=1, RMSNORM=1 (LINEAR/MOE/MLA irrelevant for dense bf16)
    cd /root/work/run && python ...

  With VLLM_ROCM_USE_AITER=1 vLLM picks "Flash Attention backend" = AiterFlashAttentionBackend
  (prefill: aiter CK flash_attn_varlen_func; decode: aiter paged_attention_v1) and aiter CK rmsnorm.
  For verl/Ray workers the same env vars must reach the worker processes.

## Patches needed (all inside aiter tree)
1. torch 2.14 headers need C++20: -std=c++17 -> c++20 (jit/core.py, jit/utils/cpp_extension.py).
2. torch 2.14 dropped torch._C._PYBIND11_COMPILER_TYPE etc: getattr(..., None).
3. pybind11 3.x docstrings: add `import typing` to check_args exec namespace and accept `X | Y` (types.UnionType).
4. csrc/cpp_itfs/utils.py hardcoded /opt/rocm -> $ROCM_PATH; drop `-mllvm -amdgpu-coerce-illegal-types=1` (unknown to this LLVM).
5. jit/core.py ignored MAX_JOBS (raised it to 0.8*ncpu); now respects explicit MAX_JOBS.

## Build cost
Pure JIT, first use only: module_aiter_enum 15 s, module_rmsnorm ~400 s (CK, MAX_JOBS=32 niced),
mha_varlen_fwd_bf16 (specialized) 33 s, pa_v1 2 s. Already built; later runs load from cache.
Other ops (MoE, gemm, MLA...) would JIT on first use.

## Correctness
- op tests (/root/work/aiter_build/test_ops.py): rmsnorm / fused-add rmsnorm / varlen FA / paged attn match fp32 refs to bf16 tolerance.
- Greedy Qwen3-4B-Base, 3 prompts x 48 tok: aiter vs no-aiter identical for >=19 tokens on every prompt
  (2 of 3 fully identical); divergence later is a bf16 near-tie, text coherent.

## Performance (GPU 3 shared with live Dr.GRPO training at ~99% util -> very noisy; alternated base/aiter runs,
## reporting best (least-interference) and median steps/s; bench: /root/work/aiter_build/bench.py, IGNORE_EOS=1, gpu util 0.15)
| config            | base best / median | aiter best / median |
|-------------------|--------------------|---------------------|
| b8  eager decode  | 89.4 / 86.9        | 94.4 / 87.5         |
| b8  CG decode     | 164.4 / 132.5      | 207.6 / 151.4       |
| b256 eager decode | 72.4 / 66.3 (n=8)  | 72.1 / 56.2 (n=8)   |
| b256 CG decode    | 74.9 / 59.6 (n=8)  | 75.1 / 44.4 (n=7)   |
| prefill 64x4000 tok (tok/s) | ~58-64k best | ~85-100k best   |
Both configs show identical-looking slow outliers (12-30 steps/s) when training is busy; not aiter-specific.
Kernel microbench (/root/work/aiter_build/micro.py, us/call):
  decode attn B=8,L=1100: triton 53 vs aiter 28; B=256,L=400-640: triton 99-152 vs aiter 112-168 (aiter ~10% slower);
  rmsnorm at decode sizes equal (~5 us, launch bound); at 8192 rows aiter 3-5x faster (prefill).
Summary: prefill ~1.5x faster; small-batch decode +5% (eager) to ~+15-25% (CG); large-batch (256) decode no gain.

## Not working
- VLLM_USE_AITER_UNIFIED_ATTENTION=1 (with VLLM_ROCM_USE_AITER_MHA=0): vLLM 0.11 bug, engine init fails with
  "RocmAttentionBackend.get_kv_cache_shape() got an unexpected keyword argument 'cache_dtype_str'" (vLLM side, not aiter).
- VLLM_ROCM_USE_TRITON_ROPE not benchmarked.

## 2026-10-30 (later): varlen flash-attn BACKWARD (training) -- fixed
Symptom: `aiter.flash_attn_varlen_func(...).sum().backward()` -> "Memory access fault by GPU ... address (nil)" + core dump.
Root cause (python wrapper bug at 2ab9f4cd, not gfx950/GQA/JIT): FlashAttnVarlenFunc.forward calls the fwd kernel with
`return_lse=return_lse` (default False), so softmax_lse is an EMPTY tensor (`tensor([])`, nullptr data) and is
saved for backward; the CK bwd (mha_varlen_bwd, mask variant) then dereferences the null LSE pointer.
aiter's own op_tests/test_mha_varlen.py only runs bwd when return_lse=True, so it never hit this.
Fix (aiter/ops/mha.py, both FlashAttnFunc and FlashAttnVarlenFunc): `return_lse=return_lse or is_grad`
(LSE still only returned to the caller if requested). Recorded in aiter_patches.diff.
Kernel selection for our case (bf16, causal, hd128, GQA 32/8): fwd = CK mha_varlen_fwd_bf16_nlogits_nbias_mask_lse_ndropout_nskip
(JIT ~35 s, built), bwd = CK mha_varlen_bwd_bf16_nbias_mask_ndropout_ndeterministic (built). The asm v3 bwd is NOT
used for causal varlen at this commit (pssk/psskddv require no-mask). Deterministic bwd would JIT another module.

Correctness (/root/work/run/fa_aiter_test.py, rel = ||a-b||/||b||, bf16 inputs, random do):
  vs Triton flash_attn:  o 5.6e-3, dq 6.9e-3, dk 7.1e-3, dv 6.8e-3 (same at 3x256, 2x1000, 15x1600, 24x1000)
  vs fp32 SDPA ref:      aiter o 5.1e-3 dq 6.5e-3 dk 6.8e-3 dv 6.4e-3 ; triton o 1.9e-3 dq 2.8e-3 dk 2.8e-3 dv 2.5e-3
  -> bf16-level, but ~2.5x the Triton error (CK rounds P to bf16 before P@V, like CUDA FA2; Triton-AMD is more precise).
  transformers _flash_attention_forward w/ packed uneven lens [37,512,1,1000,255,1600,3] + non-contig Qwen3 layout: same numbers.
  tiny 2-layer Qwen3 (random init) through patched verl apply_monkey_patch: logits rel 1.1e-2, all param grads rel 6.3e-3.
Timing (GPU 3, shared with training; min/median of 10, ms per layer, 32q/8kv heads, d128, causal):
  15x1600 fwd+bwd: triton 5.69/5.72  aiter 3.72/3.74 (1.53x) | fwd-only: triton 1.65  aiter 0.54 (3.0x)
  24x1000 fwd+bwd: triton 5.94/5.95  aiter 4.13/4.15 (1.44x) | fwd-only: triton 1.89  aiter 0.56 (3.4x)
  fa_bench2.py: tri 5.8 ms, ait 4.0 ms (earlier tri 8.2 ms was under heavier contention).
verl integration patch (NOT applied): /root/work/aiter_build/verl_aiter_fa.patch (git apply -p1 in /root/work/polyepo_fast).
  Adds verl/models/transformers/aiter_fa.py + 4-line hook at top of apply_monkey_patch. With VERL_AITER_FA=1 it calls
  transformers' lazy_import_flash_attention(None) and replaces modeling_flash_attention_utils._flash_varlen_fn/_flash_fn
  with aiter wrappers (dense path flattened to equal-length varlen). Falls back to flash_attn for dropout/softcap/alibi/
  deterministic/return_attn_probs/non-bf16/hd>256. Launch: source aiter_env.sh (or ROLLOUT_AITER=1) + VERL_AITER_FA=1;
  main_ppo forwards VERL_*/AITER_*/PYTHONPATH/GPU_ARCHS to Ray workers. Needs the aiter mha.py fix above.
