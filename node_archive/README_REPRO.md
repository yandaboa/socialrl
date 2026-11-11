# Poly-EPO math-reasoning repro on this node (4x AMD MI355X, ROCm)

Everything is under `/root/work`. Source `env.sh` first; run Python from `/root/work/run` (not `/root/work`, where the `vllm/` source tree shadows the package).

## Why the setup differs from the README
The README assumes NVIDIA (CUDA torch 2.6, flash-attn CK build, vllm 0.8.4). This node is AMD MI355X (gfx950) with ROCm 10.1 installed as pip `rocm-sdk` wheels, torch 2.14+rocm10.1, no docker and no `/opt/rocm`. Deviations (all local, nothing outside this node was touched):

| Component | Paper / README | Here |
|---|---|---|
| GPUs | 4x H200 | 4x MI355X, two runs with 2 GPUs each (Poly-EPO on GPUs 0,1; Dr.GRPO on GPUs 2,3) |
| torch | 2.6.0+cu124 | 2.14.0+rocm10.1.0 (system) |
| vllm | 0.8.4 | v0.11.0 built from source for gfx950 (`/root/work/vllm`, 3 small build patches), eager mode (torch.compile breaks on torch 2.14), no sleep mode (not supported on ROCm) so vllm keeps its KV cache resident (`VERL_VLLM_SLEEP=0`, `gpu_memory_utilization=0.4`) |
| flash-attn | CK from source | ROCm/flash-attention `main` Triton backend (`FLASH_ATTENTION_TRITON_AMD_ENABLE=TRUE`) |
| LLM judge for clustering | Gemini 2.0 Flash via `GEMINI_API_KEY` | local Qwen3-8B (non-thinking) served by `vllm serve` on `127.0.0.1:8100` (`run_judge.sh`), JSON-schema-constrained output (`JUDGE_JSON_SCHEMA=1`) |
| micro-batching | `ppo_micro_batch_size_per_gpu=1` | verl dynamic token batching (`use_dynamic_bsz=True`, 24k tokens/GPU for the actor update, 32k for log-probs); same mini-batch of 64 prompts x 8 samples, so the optimisation is unchanged, only faster |
| logging | wandb | console log files in `logs/` |
| everything else | `polyepo_qwen3_experiments/qwen3_polyepo.sh` / `qwen3_drgrpo.sh` | identical (Qwen3-4B-Base, Polaris-53K, batch 128, n=8, 1024/4096 prompt/response, lr 1e-6, clip 0.2/0.28 vs 0.2/0.2, loss agg seq-mean-token-sum-norm, no KL, temperature 1.0, val n=16) |

Code changes to the repo are in `polyepo_rocm_patches.diff` (`git diff` in `/root/work/polyepo`): env-configurable judge endpoint + optional JSON schema, optional skip of the judge-only diversity metrics in the GRPO estimator (`POLYEPO_SKIP_JUDGE_METRICS=1`, logging only), `VERL_VLLM_SLEEP=0` support, env passthrough to ray workers, and one scoping fix. vllm build patches are in `vllm_rocm_build.diff`.

## How to run
```bash
source /root/work/env.sh
# judge (GPU 0, ~57 GB)
JUDGE_EXTRA_ARGS="--enforce-eager" nohup ./run_judge.sh > logs/judge.log 2>&1 &
# Poly-EPO on GPUs 0,1 / Dr.GRPO on GPUs 2,3 (resume_mode=auto picks up ckpt/<EXP>)
GPUS=0,1 NGPUS=2 ALGO=polyepo EXP=polyepo_qwen3_4b TOTAL_STEPS=2000 TEST_FREQ=20 SAVE_FREQ=20 JUDGE_JSON_SCHEMA=1 LOGP_MAX_TOK=32768 ACTOR_MAX_TOK=24576 nohup ./run_train.sh > logs/polyepo_outer.log 2>&1 &
GPUS=2,3 NGPUS=2 ALGO=grpo    EXP=drgrpo_qwen3_4b  TOTAL_STEPS=2000 TEST_FREQ=20 SAVE_FREQ=20 POLYEPO_SKIP_JUDGE_METRICS=1 LOGP_MAX_TOK=32768 ACTOR_MAX_TOK=24576 nohup ./run_train.sh > logs/drgrpo_outer.log 2>&1 &
# metrics
python run/parse_val.py logs/train_polyepo_qwen3_4b.log      # validation tables
python run/parse_train.py logs/train_polyepo_qwen3_4b.log    # per-step training curve
```
`watchdog.sh <EXP>` relaunches a run if its driver dies (verl resumes from the latest checkpoint).

## Sanity checks done
- HF transformers greedy on first 40 MATH-500 prompts (Triton flash-attn path used for training): 77.5%; vllm greedy (rollout path): 80.0%. So both the training-side and rollout-side model paths are healthy on gfx950.
- Judge clustering on hand-written examples groups by method and flags degenerate answers as cluster 100 as intended.

## Known issues
- Standalone vllm scripts that load parquet/tokenizers before first GPU use sometimes hit `hipErrorInvalidValue` / "Couldn't create blit kernels" (COMGR compile failure) at engine start on this ROCm stack. The verl training path never hit it. Workaround that worked: keep data loading out of the vllm process (`run/gen_chat.py` + `run/score_outputs.py`).
- Baseline validation (temperature 1.0, n=16) of Qwen3-4B-Base is low in absolute terms (e.g. majority@16 on MATH-500 ~0.63) because a base model sampled at T=1.0 often degenerates; greedy accuracy is ~80%. This matches the training setup in the paper's scripts.

## Results
See RESULTS.md (generated from the logs).

## Operational notes (state at hand-off)
- Processes left running on the node: judge server (`run_judge.sh`, GPU 0), Poly-EPO run (GPUs 0,1) and Dr.GRPO run (GPUs 2,3), one `watchdog.sh` per run (relaunch + resume on crash), `judge_watchdog.sh`, `refresh_results.sh` (rewrites `RESULTS.md` every 10 min). Both runs are configured for 2000 steps (5 epochs) and will keep going; validation every 20 steps, checkpoint every 20 steps (`ckpt/<EXP>`, only the latest kept).
- Logs: `logs/train_<EXP>.log` (current), `logs/train_<EXP>.restart<N>.log` (before a relaunch), `logs/watchdog_*.log`, `logs/judge.log`, `logs/train_baseline_val.log` (step-0 eval).
- To stop everything: `pkill -f watchdog; pkill -f refresh_results; kill $(pgrep -f "[m]ain_ppo"); ray stop --force; kill $(pgrep -f "[v]llm serve")`.
- Timing on this setup: Dr.GRPO ~2 min/step, Poly-EPO ~3.5-4 min/step (the extra time is the 128 judge calls per step, ~1.2M prompt tokens through the eager Qwen3-8B judge); a 4-dataset validation (902 problems x 16 samples) takes ~15 min per run.
- Dr.GRPO was restarted once on purpose at its step-20 checkpoint to lower the dynamic-batch token caps (memory headroom); it resumed from the checkpoint, so its curve is continuous.
