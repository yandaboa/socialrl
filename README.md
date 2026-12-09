# socialrl: diversity objectives for multi-agent RL with a message board

Teams of four copies of one small LLM solve a task while coordinating through a shared message board (the s³ harness:
`message`, `read_messages`, `check_notifications`, generation in 128-token pieces under a token allowance). The model is first
taught a communication protocol by supervised fine-tuning (SFT), then trained with multi-agent RL. The question is how team
objectives that reward **distinct successful strategies** compare with **normal MARL**, above all out of distribution, where
strategies that worked in training are no longer available.

This file is the map of what has been run so far. Each experiment has its own write-up with the full tables; the numbers
below are copied from those.

## Checkpoints and data (Hugging Face, public)

| repo | content |
|---|---|
| https://huggingface.co/yandabao/s3-diversity-marl | every kept checkpoint: base models, SFT checkpoints, RL checkpoints of the maze and math runs. Each folder is a complete model directory (`from_pretrained(repo, subfolder=...)`) |
| https://huggingface.co/datasets/yandabao/s3-diversity-marl-sft-data | the SFT data of both benchmarks, the maze tree manifests, the math problem splits, the RL problem sets and the difficulty index |

The model card lists every folder with its run, objective, seed and step. Math problems come from Polaris-53K
(`POLARIS-Project/Polaris-Dataset-53K`, Apache-2.0) and MATH-500 (`HuggingFaceH4/MATH-500`).

## Team objectives

Every objective is multiplied by the same token cost. In the maze that is the s³ cost; in math it is the length discount
`1 − 0.25 × share of the team's token allowance used`.

| name in the code | team score |
|---|---|
| `team` / `any_len` (normal MARL) | 1 if any member succeeds |
| `mean` / `acc_len` (average success) | share of members that succeed |
| `poly` / `poly_len` (polychromic) | share of members that succeed × share of distinct strategies completed with success |
| `div` / `div_len` | ½ × any member succeeds + ½ × share of distinct strategies completed with success |

A "strategy" is an exit reached (maze setting A), an arithmetic family (maze setting B), or a solution approach as grouped by
a judge model (math). `poly` and `div` use the same count.

## What has been run

| dates (2026) | experiment | folder | write-up |
|---|---|---|---|
| Nov 30 | maze toy task without communication: first look at team / poly / div | `sync_comm/graph_marl` | `RESULTS.md` |
| Nov 30 – Dec 1 | maze: SFT of the exploration protocol (replication of the s³ paper's SFT stage) | `sync_comm/s3_explore` | `RESULTS.md` |
| Dec 1 | maze: RL from the SFT checkpoints, normal MARL vs poly vs div, settings A and B | `sync_comm/s3_explore` | `RL_RESULTS.md` |
| Dec 1 | maze: rerun with one diversity count for poly and div, 2 seeds | `sync_comm/s3_explore` | `FAIR_RESULTS.md` |
| Dec 2 | maze: average-success ablation (`mean`) | `sync_comm/s3_explore` | `MEAN_RESULTS.md` |
| Dec 5 | math: guided demonstrations, SFT of a claim / report protocol on Qwen3.5-4B-Base | `sync_comm/s3_math` | `README.md` |
| Dec 5 – 7 | math: RL for 200 steps, normal MARL vs polychromic, with an independent judge audit | `sync_comm/s3_math` | `README.md` |
| Dec 7 | math: difficulty index of the training problems (medium band) | `sync_comm/s3_math` | `README.md` |
| Dec 8 | math: band + dynamic sampling, average success vs polychromic, evaluated on held-out Polaris | `sync_comm/s3_math` | `README.md` |

`sync_comm/RESULTS_BLURB.md` is a one-page summary of the maze and the first math results.

**Next:** `sync_comm/s3_math/NEXT_BATCH.md` is the plan and run guide for the next batch of math runs: normal MARL, average
success and the polychromic objective on all of Polaris, each filtered on its own score before the length discount, plus a
single-agent baseline (the base model trained with Dr. GRPO), all evaluated at six checkpoints with pass@K and approach
diversity on held-out Polaris, AIME25, BeyondAIME and Minerva.

### Maze exploration (Qwen/Qwen3-1.7B)

Explorers walk a tree maze and post which door they take and which branches are exhausted. Training mazes have many
solutions; test mazes remove most of them.

- **SFT.** Scripted depth-first-search team demonstrations, 50 updates. The team checkpoint uses the two message templates in
  100% of messages and reads 99.7% of deliveries; depth-3 team success 73.4% against 6.8% for the base model.
- **Setting A** (plain trees; train with many exits, test with one). Team success on the one-exit test, two seeds: normal MARL
  34% / 0% (it collapses to one explorer or none), polychromic 87% / 76%, average success 38% / 54%; the SFT start is 98%.
  Here the diversity objective preserves what SFT gave.
- **Setting B** (each first-level branch locked behind an arithmetic family: addition easy, modular medium, multiplication
  hard; test removes the exits behind the easy family). Two seeds: normal MARL 70% / 0%, average success 62% / 6%, polychromic
  100% / 99.5%, div 98% / 100%; the SFT start is 46%. The diversity objectives learn all three families; normal MARL keeps at
  most one. With one exit left: polychromic 70% / 70%, div 51% / 72%, start 44%.
- **One count for both diversity objectives.** An earlier difference between poly and div in setting B came from the count
  they used, not from the form of the objective.

Checkpoints: `maze/base`, `maze/sft/*`, `maze/rl/*` in the model repo (13 RL runs). The normal-MARL maze checkpoints were not
kept. Launch scripts: `sync_comm/s3_explore/ops`.

### Math reasoning (Qwen/Qwen3.5-4B-Base)

Agents solve Polaris problems; each posts a `CLAIM` for the method it will use and a `REPORT` with its answer, and switches
method when a teammate with a smaller agent number holds the same one.

- **SFT** (`math/sft/update_45`). The base model follows a prompt-only protocol in about 1% of histories, so demonstrations
  are generated with the protocol's tool calls forced by a script (the model writes the plan, the claims and the mathematics),
  filtered, and re-rendered under a plain prompt. After 45 updates on 1,637 histories the protocol is followed in 71% (Polaris
  test) / 86% (MATH-500) of histories, at equal or slightly higher accuracy.
- **First RL runs** (all of Polaris, 200 steps, one seed per arm; `math/rl/normal_marl_step200`, `poly_len_step100`,
  `poly_len_step200`). On MATH-500 after 200 steps: normal MARL gets shorter and more uniform (distinct methods among correct
  solutions 1.07 by the training judge, 1.15 by an independent judge; agent accuracy 70%; 730 tokens per agent), the
  polychromic objective keeps method diversity and raises accuracy (1.91 / 1.53; 88%; 2,609 tokens). The gap between the arms
  is solid; a rise above the SFT start is not established, since part of the training judge's rise is over-counting.
- **Difficulty index** (`data/rl/train_difficulty_index.json`). A per-problem counter over the RL training set: correct answers
  out of 4 independent base-model agents. The band "1 or 2 of 4" (3,562 of 8,840 counted problems) gives a post-SFT team success
  of 0.57, against a mix of always-solved and never-solved problems on all of Polaris.
- **Band + dynamic sampling, Dec 8** (`math/rl/band_acc_len_step{110,120}`, `band_poly_len_step110`). Both arms train on the
  band, roll out 14 problems per step and train on 8 after dropping problems where all 8 teams fail or all succeed, and are
  evaluated every 10 steps on MATH-500 and on 96 held-out Polaris problems of the band. One seed per arm, stopped by the clock
  at 135 (average success) and 120 (polychromic) steps. On held-out Polaris, average success / polychromic:

  | step | team any-correct | correct agents per team (of 4) | distinct correct approaches, teams with 1+ correct | teams with 2+ distinct correct approaches |
  |---|---|---|---|---|
  | 0 | 0.531 / 0.510 | 1.14 / 1.18 | 1.51 / 1.49 | 0.19 / 0.17 |
  | 40 | 0.740 / 0.542 | 1.72 / 1.31 | 1.41 / 1.31 | 0.19 / 0.15 |
  | 80 | 0.729 / 0.688 | 1.82 / 1.75 | 1.39 / 1.53 | 0.21 / 0.24 |
  | 120 | 0.781 / 0.729 | 2.08 / 1.91 | 1.27 / 1.27 | 0.18 / 0.16 |

  Both objectives generalise to held-out problems. The polychromic arm learns more slowly (−0.066 ± 0.020 team any-correct
  pooled over steps 30–120, level by steps 100–120) and does not produce more distinct correct approaches than the baseline
  (teams with two or more: 0.181 against 0.197). MATH-500 is saturated in both arms (0.95–0.98). Token use grows in both.

## Where the evidence stands

- **Maze:** the diversity objectives generalise out of distribution where normal MARL and the average-success ablation
  collapse onto one strategy. One or two seeds per arm.
- **Math:** against normal MARL (any-correct reward) the polychromic objective keeps method diversity and accuracy. Against the
  average-success baseline on medium-difficulty problems it shows no diversity gain so far and is somewhat slower. There is
  no math test yet in which a trained-on strategy is removed, so the generalisation claim rests on the maze.
- **Judge:** the math approach count comes from a 4B judge that over-counts; only the first RL runs have an independent audit.

## Code map

| path | what it is |
|---|---|
| `sync_comm/async_rl/s3_rollout.py` | the s³ rollout harness (tools, pieces, allowance) |
| `sync_comm/verl_s3` | RL trainer on verl 0.9.1: team scores, judge, `run_verl_s3.sh`, `oversample_sampler.py` (dynamic sampling) |
| `sync_comm/s3_explore` | maze: demonstrations, SFT, RL objectives, evaluation, replay page |
| `sync_comm/s3_math` | math: protocol, guided generation, SFT, RL launch scripts (`ops/`), difficulty index, reports |
| `sync_comm/graph_marl` | the earlier maze toy task without communication |
| `sync_comm/results` | the small result files behind the tables |
| `s3verl` | the verl source tree the trainer runs on, with its patches |

Earlier work in this repository (communication-protocol evaluations, the async messaging runs, serving speed-ups) has its own
notes: `COMM_PROTOCOLS_REPORT.md`, `S3_MESSAGING_FINDINGS.md`, `POLYEPO_OPTIMIZATION.md`, `sync_comm/PROTOCOLS.md`.

## Running a math RL arm

On a 4-GPU pod, after `ops/rl_bringup.sh HOST` (environment, judge, data) and from `sync_comm/s3_math`:

    hf download yandabao/s3-diversity-marl --include "math/sft/update_45/*" --local-dir /workspace/ckpt
    RUN=my_run MODEL=/workspace/ckpt/math/sft/update_45 ARM=poly_len GPUS=0,1,2,3 PIN=0 SEED=1 STEPS=200 \
      DIFFICULTY=1 OVERSAMPLE=14 VAL_BATCH=196 bash ops/rl_start.sh

The launcher's defaults since the evening of Dec 8 follow Poly-EPO (`OBJECTIVE=team_mean`: no division by the standard deviation;
`DIV_COUNT=all`: approaches of all solutions count); the runs above used `OBJECTIVE=team_grpo DIV_COUNT=correct`.
`ARM` is `any_len`, `acc_len`, `poly_len` or `div_len`; `DIFFICULTY=1` trains on the band; `OVERSAMPLE=14` turns on dynamic
sampling; `PIN=0` is for a ROCm run that owns every GPU of the pod. On ROCm the SFT checkpoint first needs the base model's
`mtp.*` tensors (`ops/graft_mtp.py CKPT_DIR BASE_DIR`). The header of `ops/rl_start.sh` documents every switch.
`python3 overnight_report.py LOG_ROOT` prints the tables of the Dec 8 runs; `rl_report.py RUN:LABEL ...` does the same for any set of runs.
