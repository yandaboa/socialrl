# s³ diversity training on TPUs (v6e)

The GPU runs use verl (`verl_s3/run_verl_s3.sh`): trainer, rollout engine and judge share every GPU. That layout does not
exist on a TPU, for two measured reasons:

- **A chip is opened by one process only.** A second process on the same chip fails with
  `Failed to acquire a TPU device node '/dev/vfio/0'`. Trainer, policy server and judge each need their own chips.
- **A v6e chip has 32 GB.** Float32 weights, gradients and Adam state of the 4B model are 67 GB, so the update has to be
  sharded over several chips whatever the speed.

So the TPU port is a small loop of its own, with the rollout harness, team scores and advantages imported unchanged from
the GPU code.

```
policy servers   vllm-torchtpu, one per chip        serve.sh (RELOAD=1)
judge server     vllm-torchtpu, one chip            serve.sh (TEXT_ONLY=1), only for arms that use the judge
trainer.py       one process per training chip      torchrun; two ways to hold the weights (below); core in tcore.py
loop.py          rollouts over HTTP -> scores -> advantages -> batch file -> trainer -> weight reload -> evaluation
```

| File | What it is |
|---|---|
| `run_rl.sh` | Start or resume a run on the VM. Same arms and settings as `s3_math/ops/rl_start.sh`. |
| `loop.py` | The loop. Reuses `S3Rollout`, `VerlS3.team`, `_group`, `_write`; reimplements the oversampling rule of `verl_s3/oversample_sampler.py`. |
| `trainer.py`, `tcore.py` | The update: old log-probs, PPO loss as in `run_verl_s3.sh` (clip 0.2 / 0.28, dual clip 3, grad clip 0.3, AdamW 1e-6, seq-mean-token-sum-norm over 8192), weight export, checkpoints. `PLAT=tpu\|cuda\|cpu`. |
| `serve.sh` | One vllm-torchtpu server on one chip. |
| `vm_setup.sh` | Environments and models on a new VM (about 3 minutes). |
| `ops/tpu_request.sh`, `ops/tpu_guard.sh` | Request a VM; the guard deletes it after a set number of hours. |
| `ops/tpu_push.sh`, `ops/tpu_pull_logs.sh` | Copy code to the VM; copy logs back continuously. |
| `ops/bucket_sync.sh` | Copy a run to the bucket after each checkpoint (Spot resume). |
| `probe_train.py`, `bench_serve.py`, `check_serve.py`, `ops/probe_*.sh` | The hardware probe. |
| `test_trainer.sh`, `test_loop.sh`, `test_local.py`, `fake_vllm.py` | Workstation tests on two GPUs with Qwen3.5-0.8B. |

## Run

```bash
# workstation
bash tpu/ops/tpu_request.sh yanda-run1 v6e-8 12 1        # name, size, hours until the guard deletes it, 1 = Spot
bash tpu/ops/tpu_push.sh yanda-run1
gcloud compute tpus tpu-vm ssh yanda-run1 --zone=us-east1-d

# on the VM
bash ~/work/sync_comm/tpu/vm_setup.sh
RUN=poly1 ARM=poly_len OVERSAMPLE=14 SCHEDULE=lag1 BUCKET=gs://weird-lab-research-tpu-runs/yanda/runs \
  bash ~/work/sync_comm/tpu/run_rl.sh
tail -f ~/work/runs/poly1/train.log
```

Arms: `any_len` (normal MARL), `acc_len` (average success), `poly_len`, `div_len` (the two diversity objectives; they share
the count over distinct strategies, `DIV_COUNT`), `solo_len`. Chips: `TRAIN_CHIPS=0,1,2,3 POLICY_CHIPS=4,5,6 JUDGE_CHIP=7`.

After a Spot preemption: request a new VM, set it up, and run the same `run_rl.sh` line. It restores the run from the
bucket and continues from the last saved step. The problems of a step depend only on the seed and the step number.

## Two ways to run the update (`SHARD`)

- `SHARD=fsdp2`: float32 weights, gradients and Adam state sharded over the training chips with FSDP2, bfloat16 compute.
  Needs the TPU distributed backend (`tpu_dist`) and FSDP to work there. **Not yet run on a TPU.**
- `SHARD=host`: every training chip holds the whole model in bfloat16 and only computes gradients. The float32 weights and
  AdamW live in host memory (a v6e-8 host has 1.4 TB). Once per gradient step, gradients go chip -> shared memory, rank 0
  sums, clips and steps, and the new weights go back. No collectives on the chips, so each chip's graph is static and can
  be compiled (`COMPILE=1`), and nothing depends on `tpu_dist`. Micro-batch gradients accumulate on the chip in bfloat16
  (in the GPU runs they accumulate in float32). **Not yet run on a TPU.**

On two GPUs both give the reference gradient norms and update direction (see Tests).

## Schedules

- `SCHEDULE=sync`: rollout, update, reload, next rollout. Same data flow as the GPU runs. Training chips idle during
  rollouts and server chips idle during updates, because chips cannot be shared.
- `SCHEDULE=lag1`: the next rollout runs while the trainer updates, and servers reload at the next rollout boundary. Each
  rollout comes from one policy version, one update behind the weights it trains. A step costs the longer of the two
  phases instead of their sum. Not directly comparable with the synchronous GPU runs.

How `lag1` handles the one-update lag:

- **Old log-probs come from the sampling weights.** The batch carries the version that generated it; the trainer keeps the
  weights from before its last update and computes the old log-probs with them, so the PPO ratio and clip are taken
  against the policy that sampled the data (`--behaviour 1`, the default; not available with `SHARD=host`).
- **One version per rollout, whole batches.** A step waits for every team, so no team mixes versions and short teams
  are not over-sampled (the reward has a length discount).
- **Advantage centred within the problem.** Team score minus the mean of the problem's 8 teams, all from the same version.
- Not used: truncated importance weights, staleness-based dropping. Measured on MI355X (Dec 17): the KL between the
  sampling and the current weights at the first gradient step is about 1e-5.

## On GPU pods (MI355X, Dec 17)

The same loop runs on GPUs with `run_rl_gpu.sh` (after `s3_math/ops/rl_bringup.sh HOST`); it is the async alternative to
`s3_math/ops/rl_start.sh`, with the settings of `s3_math/NEXT_BATCH.md` as defaults.

```bash
cd /workspace/sync_comm
(RUN=s3m_poly_a1 ARM=poly_len setsid nohup bash tpu/run_rl_gpu.sh > /workspace/logs/run_rl_s3m_poly_a1.log 2>&1 < /dev/null &)
(RUN=s3m_poly_a1 setsid nohup bash tpu/ops/gpu_watchdog.sh > /workspace/logs/watchdog_s3m_poly_a1.log 2>&1 < /dev/null &)
# workstation: logs every 4 minutes, checkpoints as they appear
bash tpu/ops/gpu_pull.sh HOST s3m_poly_a1
```

Layout on two GPUs: GPU 1 runs a policy server (3/4 of the teams) and the judge; GPU 0 runs the trainer (one process,
float32, 109 GiB peak) and a small policy server (1/4 of the teams).

| Measured on 2x MI355X, 16 problems rolled, 8 trained | |
|---|---|
| This loop, `lag1` | 215 to 230 s per step (rollout 212 to 230 s, update 165 s in parallel) |
| verl, synchronous, same GPUs | 340 s for its one completed step (rollout 195, old log-probs 38, update 98); its rollout engine then crashed |
| Trainer, forward + backward | 11 to 12k tokens/s with gradient checkpointing (verl's packed trainer: 17.7k) |
| One policy server | saturates near 9 to 10k generated tokens/s, so generation is the bottleneck |
| Trainer vs server log-probs of a server sample | mean absolute difference 0.02 |
| Checkpoint (weights + resume state) | 21 s |

## On a plain CUDA machine (8x H200, Dec 17)

A machine without the vLLM image and without root (the shared 8x H200 box): everything lives under one directory, here `ROOT`.

```bash
bash s3_math/ops/push.sh HOST ROOT                      # workstation: the code to ROOT/sync_comm
ssh HOST 'bash ROOT/sync_comm/tpu/ops/box_setup.sh'     # once, 2 minutes: uv venv (vLLM 0.34.0, torch 2.14), base + judge models, SFT checkpoint
# two runs of 4 GPUs each on one machine: separate GPUs and separate PORT0
L="TRAIN_GPUS=0,1 POLICY_GPUS=2,3,0,1 JUDGE_GPU=3 PORT0=8100"; R="TRAIN_GPUS=4,5 POLICY_GPUS=6,7,4,5 JUDGE_GPU=7 PORT0=8400"
C="STEPS=200 PROMPTS=8 MINI=4 OVERSAMPLE=16 SEED=1 JUDGE=1 HELDOUT=all TEST_FREQ=20 SAVE_FREQ=10 JUDGE_UTIL=0.27 POLICY_UTILS=0.85,0.58,0.33,0.33 POLICY_WEIGHTS=3,2,1,1"
env $C $L RUN=s3m_poly_h1 ARM=poly_len bash ROOT/sync_comm/tpu/run_rl_gpu.sh
env $C $R RUN=s3m_any_h1  ARM=any_len  bash ROOT/sync_comm/tpu/run_rl_gpu.sh
RUN=s3m_poly_h1 nohup bash ROOT/sync_comm/tpu/ops/gpu_watchdog.sh > ROOT/logs/watchdog_s3m_poly_h1.log 2>&1 &     # same for the other run
ROOT=ROOT bash tpu/ops/gpu_pull.sh HOST s3m_poly_h1 ~/models/s3math_rl/h200                                        # workstation: local copy
```

Layout per run (an H200 has 141 GB): two training GPUs (FSDP2, peak 65 GiB each) that each also run a small policy server, one GPU
with a full policy server, one with a policy server and the judge. MTP drafts are off (the SFT checkpoint has no MTP head; with the
head grafted the drafts were accepted 44% / 23% of the time and the step time did not change).

Measured Dec 17, `poly_len`, 16 problems rolled out and 8 trained per step, 4 to 5 steps per layout (the first step compiles kernels and is not counted):

| Layout on 4 H200 | Rollout | Update (wall) | Step | Limited by |
|---|---|---|---|---|
| 1 training GPU, 3 policy servers | 145 to 151 s | 205 to 240 s | about 210 to 240 s | update (one H200: old log-probs 35 s + update 155 s, the same as one MI355X) |
| 2 training GPUs, 2 policy servers | 196 to 198 s | 100 to 130 s | about 190 s | rollouts (the training GPUs idle a third of the time) |
| 2 training GPUs that also serve, 2 policy servers | 143 to 168 s | 147 to 188 s | 152 to 193 s, mean 172 s | both |
| the same with MTP drafts | 143 to 161 s (one 231 s) | 148 to 167 s | 160 to 235 s, mean 182 s | both |

A resume state takes 40 to 46 s to write on this machine, so `RESUME_FREQ` stays 0 (one every `SAVE_FREQ=10` steps). A policy
server grows about 7 GB past its `--gpu-memory-utilization` share while running: 0.85 for a server that has the GPU to itself,
0.33 next to a training process (0.38 left 6 GB free).

## One fast run on all 8 H200 with the Qwen4-35B-A3B judge (Dec 23)

Where the time went in the Dec 19 runs, and what replaced it:

- One Python process handled every generated token as its own event and capped generation at about 13k tokens/s in total, whatever the
  number of GPUs. `STREAM_INTERVAL=16`: the servers send groups of 16 tokens. Pieces are still cut at exactly 128 tokens.
- Training GPUs shared with a policy server, and FSDP2. `SHARD=dp`: whole float32 model per GPU, gradients summed once per gradient step,
  weights written by all ranks, checkpoints written in the background. Same batch, loss and first gradient norm as FSDP2.
- The judge at the end of the step. All teams finish within seconds of each other, so one judge GPU adds 30 s while the policy GPUs idle.
  `JUDGE_GPU=3,4,5,6,7` runs a judge replica next to every policy server (`JUDGE_UTIL=0.60`, `POLICY_UTILS=0.27`).

The judge is the full-precision model: the FP8 version runs at the same speed here (about 49k prompt tokens/s per GPU) and agrees less with the
DeepSeek labels (balanced accuracy 0.740 against 0.773). It needs a vLLM nightly, in its own environment (`venv_judge`, `JUDGE_VENV`).

## Checkpoints

- `ckpt/step_N`: bfloat16 text-model weights under the original tensor names, with config. 8 GB.
- `ckpt/resume_step_N`: float32 weights and optimizer state. 50 GB; only the newest is kept.
- Servers always start from the starting checkpoint and load the trainer's weights before the first rollout.

## Differences from the GPU runs

- The trained model is the text-only `Qwen3_5ForCausalLM` (no vision tower, no MTP head). Its logits equal the full
  model's exactly (checked on 0.8B).
- Sequences are assigned to gradient steps at random, `MINI` problems' worth per step.
- The first `PROMPTS` unfiltered problems in dataset order are trained on.
- Data order is a seeded shuffle, not verl's sampler, so the problems differ from a GPU run with the same seed.

## Tests on the workstation

```bash
bash tpu/test_trainer.sh        # 2 GPUs: three steps, checkpoint, resume; resumed step must match the straight one
bash tpu/test_loop.sh sync      # stand-in server + real trainer + loop: oversampling, evaluation, checkpoints
bash tpu/test_loop.sh lag1
```

`SHARD=host bash tpu/test_trainer.sh` runs the same test with the host-memory optimizer.

Checked there (Dec 16), against an unsharded update of the same batch (gradient norms 1.2322 and 0.0750):

| Mode | Gradient norms | Cosine of the weight update with the reference |
|---|---|---|
| `fsdp2`, 2 GPUs | 1.2316, 0.0750 | 0.986 to 0.994 |
| `host`, 2 GPUs | 1.2317, 0.0748 | 0.988 to 0.998 |

In both modes a resumed run reproduces the next step to one bfloat16 rounding step of the exported weights.

## Measured on v6e (Dec 16, one chip, Qwen3.5-4B-Base, bfloat16 weights)

From the 18 minutes of the first probe VM, before it was preempted. Everything not listed is unmeasured.

| What | Result |
|---|---|
| Host of a `v6e-8` | 180 vCPU, 1.4 TB RAM, 97 GB disk, `/dev/shm` 709 GB, 8 chips of 32 GB |
| Setup (`vm_setup.sh`) | about 3 minutes including 17 GB of models |
| Chip binding | `TPU_VISIBLE_DEVICES=N` per process; a second process on a chip is refused |
| Forward only, eager | 4.5k tok/s at 1x1024, 5.1k at 1x4096, 3.6k at 1x8192, 6.4k at 8x1024 |
| Forward only, `TORCH_TPU_DEFER_AND_FUSE=1` | 6.8k tok/s at 1x1024, 8.6k at 1x4096 |
| Forward only, `torch.compile(backend="tpu")` | 18.0k tok/s at 1x1024; first call 62 s |
| Forward + backward, eager, gradient checkpointing | 0.9k tok/s at 1x1024 and 1x4096; 1.0k to 1.1k with defer-and-fuse |
| Forward + backward, compiled, gradient checkpointing | 0.8k tok/s at 1x1024 (no gain: checkpointing breaks the compiled graph) |
| Forward + backward at 1x8192, eager | out of memory |
| Output layer memory, eager | logits are freed late; a sync per 512-position chunk brings a 4096-token forward from 17.6 to 9.3 GiB |
| Policy server cold start | 271 s (vllm-torchtpu 0.34.0, Qwen3.5-4B-Base, one chip) |

For scale: the MI355X trainer does 17.7k tok/s per GPU forward + backward. Transformers falls back to its pure-PyTorch
Gated DeltaNet kernels on TPU, which is the likely reason for the eager speed.

Spot: the first VM was preempted 18 minutes after going live; a second request waited 53 minutes and was reclaimed while
provisioning; an on-demand `v6e-8` request was refused ("Insufficient capacity"). `torch_tpu` 0.3.0 needs torch <= 2.15.
