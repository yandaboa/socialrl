# s3_math: SFT start for the s³ protocol on math, then RL

The math counterpart of `s3_explore`: teach Qwen3.5-4B-Base a claim / report protocol on Polaris problems by supervised
fine-tuning, then run normal MARL and the diversity objectives from that checkpoint with the existing `verl_s3` trainer.
The harness is `async_rl/s3_rollout.py` unchanged (message / read_messages / check_notifications, 128-token pieces,
allowance 6,144 tokens, teams of 4).

## Protocol

Two message templates, like the maze's claim and exhaustion report:

    CLAIM: <method name> | <key idea in one line>
    REPORT: <method name> | answer: <answer>

An agent lists two or three methods, claims one, reads every notification, and applies one rule: if a teammate with a
smaller agent number holds the same method, it switches to a method nobody has claimed (if it has none, it says so and
stays). It reports its answer before its final boxed answer.

## Pipeline

| step | script | note |
|---|---|---|
| data split | `prep_data.py` | Polaris-53K → 7,700 SFT problems, 300 test, 45,291 RL problems; first 100 MATH-500 as validation |
| demonstrations | `gen_teams.py --guided 1 --prompt m_guide_v1` (`guided.py`) | the script forces the protocol's tool calls and decision lines; the model writes the plan, the claims and all mathematics; a judge (Qwen3-4B-Instruct-2507) decides which claims name the same method |
| filter | `filter_bc.py` | keeps histories with a correct answer that follow the protocol; re-renders them under the plain prompt (`protocol.py` `m_plain`), so the protocol has to be learned; never selects on the number of distinct methods |
| SFT | `sft_train.py` | AdamW, lr 1e-5, 8 packs × 32,768 tokens per update; `--workers` spreads the passes over several GPUs; writes `generation_config.json` (see below) |
| evaluation | `ops/eval.sh`, `metrics.py` | plain prompt, nothing forced; protocol rates, distinct methods (judge), accuracy, tokens |
| RL | `ops/rl_setup.sh`, `ops/rl_start.sh`, `ops/rl_watchdog.sh` | `verl_s3` on CUDA or ROCm (`PLAT`, picked from the pod); arms `any_len` (normal MARL), `poly_len`, `div_len` |

Prompt-only generation does not work with the 4B base model (about 1% of histories follow the protocol), which is why
generation is guided.

The Base tokenizer's end-of-sequence token is `<|endoftext|>`, but every chat turn ends with `<|im_end|>`. Without a
`generation_config.json` that lists both, vLLM does not stop at the end of a turn and the policy runs on into invented
turns. `sft_train.py` writes that file into every checkpoint; `base_eos` below is the base model with the same file.

## Round 1 (Dec 5 2026)

3,200 guided teams on the SFT problems → 1,702 kept histories (1,637 train, 65 validation) of 12,800 → SFT from
Qwen3.5-4B-Base, 45 updates (about 2 passes). Evaluation under the plain prompt, 4 agents, allowance 6,144:

| model | set | teams | any correct | agent accuracy | tokens / agent | claim first | read on notice | protocol-valid history | distinct methods, first → final |
|---|---|---|---|---|---|---|---|---|---|
| base, messaging | MATH-500 val | 100 | 0.92 | 0.777 | 1,371 | 0 | 0.93 | 0 | – |
| base, no communication | MATH-500 val | 100 | 0.97 | 0.840 | 1,387 | – | – | – | – |
| SFT update 30 | MATH-500 val | 100 | 0.91 | 0.795 | 1,509 | 0.98 | 1.00 | 0.84 | 1.57 → 2.21 |
| **SFT update 45** | MATH-500 val | 100 | 0.92 | 0.795 | 1,542 | 0.99 | 1.00 | 0.86 | 1.69 → 2.32 |
| base, messaging | Polaris test | 300 | 0.473 | 0.236 | 3,557 | 0 | 0.93 | 0 | – |
| base, no communication | Polaris test | 300 | 0.640 | 0.386 | 4,542 | – | – | – | – |
| SFT update 30 | Polaris test | 300 | 0.477 | 0.273 | 2,776 | 0.98 | 1.00 | 0.68 | 2.15 → 2.56 |
| **SFT update 45** | Polaris test | 300 | 0.517 | 0.309 | 3,028 | 0.97 | 1.00 | 0.71 | 2.37 → 2.74 |

A history is protocol-valid when it claims first, reads every notification, sends only template messages, reports its
true answer and ends with its own boxed answer. Open points: only about 20% of the duplicate claims an agent has read get
resolved by a switch (judge's grouping), and the team without communication still has the highest any-correct rate.

Control, SFT update 45 under the no-communication prompt: any-correct 0.96 (MATH-500) and 0.587 (Polaris test), but it ends on
its own in only about 10% of histories and spends the whole allowance (the prompt without tools is outside what it was
trained on), so this does not isolate its solo mathematics.

Files: summaries under `runs/pod/eval/<model>/` (not tracked; copies of the summaries in `../results/s3_math/evals/`), SFT checkpoint
`update_45` copied to `~/models/s3math_sft_r1_u45`.

## RL from the SFT checkpoint

    RUN=s3m_any_s1  MODEL=/workspace/ckpt/sft_r1/update_45 ARM=any_len  GPUS=0,1 ops/rl_start.sh
    RUN=s3m_poly_s1 MODEL=/workspace/ckpt/sft_r1/update_45 ARM=poly_len GPUS=2,3 ops/rl_start.sh

Same start, same data order, plain prompt, 8 problems × 8 teams × 4 agents per step, `team_grpo` advantage, lr 1e-6.
`any_len` = any-correct × length discount (the s³ reward); `poly_len` = mean correctness × distinct approaches among
the correct solutions / 4 × the same discount; `div_len` = (half any-correct + half that count / 4) × the same discount.


**Launcher defaults changed on the evening of Dec 8** to match Poly-EPO: `OBJECTIVE=team_mean` (a team's advantage is its score minus the
mean of the problem's teams, no division by the standard deviation) and `DIV_COUNT=all` (approaches of all solutions count,
not only those of the correct ones). Everything reported in this file up to Dec 8 was run with
`OBJECTIVE=team_grpo DIV_COUNT=correct`; pass both to reproduce it.

The normal-MARL arm runs without a judge, so its logged `clusters_correct` is a placeholder: comparing diversity across
arms needs the saved evaluation transcripts judged offline.

On MI355X (`PLAT=rocm`) the rollout engine drafts with the model's multi-token-prediction head. `sft_train.py` does not save
that head, so put the base model's back first: `python3 ops/graft_mtp.py /workspace/ckpt/sft_r1/update_45 /workspace/models/base`.

### First runs (Dec 5–6 2026, 6x RTX PRO 6000, one seed per arm; `poly_len` stopped early)

Two GPUs per arm, 8 problems per step. A step took about 340 s for normal MARL and about 590 s for `poly_len` (judge on a
spare GPU). Evaluations of exported checkpoints with `ops/eval_ckpt.sh` (plain prompt, same sets as the SFT table):

| model | set | teams | any correct | agent accuracy | tokens / agent | ends with own answer | protocol-valid history | distinct methods, first → final | distinct methods among correct | duplicates resolved |
|---|---|---|---|---|---|---|---|---|---|---|
| SFT update 45 (start) | Polaris test | 300 | 0.517 | 0.309 | 3,028 | 0.77 | 0.71 | 2.37 → 2.74 | 0.95 | 0.22 |
| normal MARL, step 70 | Polaris test | 300 | 0.513 | 0.313 | 1,985 | 0.88 | 0.82 | 2.18 → 2.30 | 0.83 | 0.06 |
| `poly_len`, step 50 | Polaris test | 300 | 0.537 | 0.350 | 4,313 | 0.56 | 0.50 | 2.19 → 2.51 | 0.99 | 0.18 |
| SFT update 45 (start) | MATH-500 val | 100 | 0.92 | 0.795 | 1,542 | 0.93 | 0.86 | 1.69 → 2.32 | 1.87 | 0.22 |
| normal MARL, step 70 | MATH-500 val | 100 | 0.93 | 0.772 | 968 | 0.96 | 0.90 | 1.65 → 1.76 | 1.44 | 0.04 |
| `poly_len`, step 50 | MATH-500 val | 100 | 0.94 | 0.865 | 2,162 | 0.84 | 0.80 | 1.59 → 2.27 | 2.03 | 0.21 |

One seed and different step counts, so read these as direction only: normal MARL gets cheaper and stops switching methods;
`poly_len` keeps switching and gains accuracy, but its token use grows (only 56% of its Polaris histories end with the
agent's own answer inside the allowance), so the length discount is too weak for it. All method counts are the judge's
grouping of the claims.

In-training evaluation (MATH-500 val, 100 teams) at the end of each run: normal MARL finished its 200 steps at any-correct
0.89 (0.94 at step 0), agent accuracy 0.70 (0.80), 730 tokens per agent (1,466); `poly_len` at step 100 was at 0.96 (0.92),
0.88 (0.79), 2,582 tokens (1,667), and on its training problems only 42% of the histories still ended inside the allowance.
Diversity of the same in-training evaluations (MATH-500 val, 100 teams per step), judged offline for both arms with the
training judge (`rl_diversity.py`; it reproduces the diversity arm's logged counts within 0.01). Distinct approaches among a
team's correct solutions, and the same over teams with at least two correct agents:

| step | normal MARL | normal MARL, ≥ 2 correct | `poly_len` | `poly_len`, ≥ 2 correct |
|---|---|---|---|---|
| 0 | 1.53 | 1.69 | 1.49 | 1.67 |
| 50 | 1.32 | 1.48 | 1.48 | 1.58 |
| 100 | 1.31 | 1.47 | 1.57 | 1.66 |
| 150 | 1.19 | 1.36 | – | – |
| 200 | 1.07 | 1.23 | – | – |

Paired over the 100 problems: `poly_len` minus normal MARL at step 100 is +0.26 (standard error 0.10); normal MARL from step
0 to step 200 is −0.46 (0.08); `poly_len` from step 0 to step 100 is +0.08 (0.11). So normal MARL's teams converge on one
approach while `poly_len` holds the SFT start's diversity; it does not raise it. One seed, an in-distribution set, a 4B judge.

Second opinion on the judge (`rl_diversity_audit.py`: `openrelay/deepseek-v4.1-flash-abliterated` counts the methods actually
executed, same teams; 466 of the 500 teams answered). Distinct approaches among correct solutions, 4B judge / DeepSeek:

| step | normal MARL | `poly_len` |
|---|---|---|
| 0 | 1.52 / 1.32 | 1.56 / 1.40 |
| 100 | 1.31 / 1.27 | 1.62 / 1.54 |
| 200 | 1.10 / 1.15 | – |

The 4B judge over-counts at the SFT start (by 0.16 to 0.21) and hardly at all later (+0.08 for `poly_len` at step 100), so
the over-count does not grow under the diversity reward in the first 100 steps (it does in the second 100, below). By DeepSeek, `poly_len` minus normal MARL at step 100 is +0.22
(standard error 0.08), `poly_len` from step 0 to 100 is +0.13 (0.09), and normal MARL from step 0 to 200 is −0.18 (0.07):
the same direction as the 4B judge, with a smaller collapse for normal MARL. DeepSeek also says that in 84–96% of teams some
agent claims a different approach but carries out a teammate's computation.

`poly_len` was stopped at step 106 to move off the RTX pod. Exported checkpoints (normal MARL step 200, `poly_len` step 100) and all training
and evaluation transcripts are in `~/models/s3math_rl/`.

### `poly_len`, steps 100 to 200 (Dec 6–7 2026, 4x B300)

Run `s3m_poly_s1_from100`: `poly_len` continued from the step-100 export (weights only, so a fresh optimizer; `DATA_SEED=2`),
100 more steps at 173 s per step, so its step k is arm step 100 + k. In-training evaluation (MATH-500 val, 100 teams, 4B judge):

| arm step | any correct | agent accuracy | tokens / agent | distinct approaches among correct | same, ≥ 2 correct |
|---|---|---|---|---|---|
| 100 | 0.97 | 0.882 | 2,406 | 1.58 | 1.66 |
| 150 | 0.95 | 0.870 | 2,540 | 1.72 | 1.85 |
| 200 | 0.97 | 0.882 | 2,609 | 1.91 | 1.99 |

DeepSeek audit of the same teams (282 of 300 answered). Distinct approaches among correct solutions:

| arm step | 4B judge | DeepSeek | 4B − DeepSeek (standard error) |
|---|---|---|---|
| 100 | 1.60 | 1.36 | +0.24 (0.07) |
| 150 | 1.76 | 1.47 | +0.29 (0.09) |
| 200 | 1.87 | 1.53 | +0.35 (0.09) |

Unlike the first 100 steps, the 4B judge's over-count grows here: it sees +0.27 from arm step 100 to 200 on these teams,
DeepSeek +0.17, so roughly 40% of the rise that the reward paid for is not confirmed. Paired by problem, by DeepSeek:
step 200 minus step 100 of this run +0.18 (0.07); step 200 minus the SFT start +0.16 (0.09); step 200 minus normal MARL at
step 200 +0.39 (0.08). Noise check: this run's step-0 evaluation and the RTX run's step-100 evaluation use the same weights
and differ by −0.14 (0.08) by DeepSeek (1.36 against 1.54), so a single evaluation moves by about that much; measured from
the RTX evaluation, step 200 is level with step 100. The solid result is the gap to normal MARL; a rise above the SFT start
is not established. Accuracy held and token use kept growing (2,406 → 2,609). One seed.

Exported checkpoint: `~/models/s3math_rl/s3m_poly_s1_from100_step100` (arm step 200); transcripts in `logs/s3m_poly_s1_from100/`.

Curves of both arms (reward, success rates, approach counts, tokens, message-board use, entropy, loss, gradient norm): `python3 rl_curves.py` writes
`runs/rl_curves/{train,val}.json` from the local logs; `runs/rl_div/any_val.jsonl` now holds the offline judge's counts for normal
MARL at all 21 evaluations (1.53 at step 0, 1.30 to 1.34 over steps 40–100, 1.07 at step 200).

Message-board use on MATH-500 val, step 0 → 200 (counted from the evaluation transcripts with `metrics.agent_metrics`):

| | normal MARL | `poly_len` |
|---|---|---|
| messages sent per agent | 2.39 → 1.80 | 2.39 → 2.68 |
| claims per agent | 1.39 → 0.99 | 1.40 → 1.81 |
| agents that claim more than once | 37% → 2% | 36% → 71% |
| `read_messages` calls per agent | 3.17 → 1.83 | 3.17 → 4.07 |
| teammates' messages that get read | 80% → 70% | 81% → 86% |
| agents whose last report carries their final answer | 91% → 80% | 89% → 80% |
| protocol-valid histories | 89% → 73% | 84% → 72% |

Normal MARL stops re-claiming within about 50 steps. `poly_len` first drifts the same way (26% re-claim at step 100) and then
turns: the rise in re-claims and reads is all in steps 100 to 200, together with the rise in the judge's approach count. In both
arms no agent's final answer first reaches it in a teammate's message (rule-based check, boxed answers only).

## Harder training problems: the difficulty index (Dec 7 2026)

The RL runs above train on all of Polaris. After SFT the team any-correct rate there averages about 0.5 (0.46–0.53 in the first
20 steps), but as a mix: over the full runs all 8 teams fail in 12–16% of the problems (every reward is zero, so no advantage
under `team_grpo`) and all 8 succeed in 18–27% (the teams then differ only in length and, for the diversity arm, the approach
count); only about a quarter have 3 to 5 of the 8 teams succeed. `difficulty_index.py` keeps a per-problem counter so a run can train only on problems where a team succeeds
about half the time. It is a counter over `data/rl/train.parquet`, not a second dataset:

- **Counter:** correct answers out of 4 independent single agents of the base model (plain prompt, no message board, same
  allowance), on a random sample of the training problems (`runs/difficulty/run.sh`, about 700 problems/hour on two RTX 4090s;
  5,080 came from a 4x MI355X pod: 12–16k tokens/s per card with `--attention-backend ROCM_AITER_UNIFIED_ATTN` and 512
  sequences, 3,929 problems in 24 minutes).
- **Band:** a problem is selected when 1 or 2 of the 4 are correct (`data/rl/train_difficulty_index.json`: rule, counts, the
  calibration below).
- **Use:** `DIFFICULTY=1 ... ops/rl_start.sh` filters the run's own copy of `train.parquet` to the band
  (`DIFFICULTY_LO` / `DIFFICULTY_HI` override it).

Is team success the same as "any of 4 independent agents"? Not quite. Within a problem, teammates are positively correlated:
regrouping the 32 agents of a training problem at random would give any-correct 0.53 (normal MARL, steps 0–19) and 0.62
(diversity arm) against 0.46 and 0.53 observed, and the gap is widest for mid-difficulty problems (0.66 observed against 0.80–0.83).
So the band is calibrated on data instead of the independence formula. On the 300 held-out Polaris problems:

| base single agents correct (of 4) | problems | post-SFT team any-correct | post-SFT agent accuracy |
|---|---|---|---|
| 0 | 108 | 0.22 | 0.11 |
| 1 | 53 | 0.43 | 0.23 |
| 2 | 43 | 0.67 | 0.41 |
| 3 | 60 | 0.77 | 0.53 |
| 4 | 36 | 0.92 | 0.56 |

Direct check on the training set: post-SFT (update 45) teams with the message board, 2 teams on each of 200 in-band problems,
succeed in 0.573 of teams (se 0.028): 0.495 where the base count is 1 and 0.663 where it is 2. One of the two teams succeeds
and the other fails in 38% of these problems. Counts (8,840 problems): 3,059 / 1,900 / 1,662 / 1,366 / 853 problems with 0 / 1 / 2 / 3 / 4 correct, so 3,562 (40%) are in
the band. A 200-step run uses 1,600; the rest is headroom for dynamic sampling (dropping problems where all 8 teams fail or
all succeed, estimated at about 15% of the band, and rolling out 14 problems per step to keep 8 uses 2,800). Dynamic sampling
and the harder evaluation set (the 96 held-out Polaris problems of the band; MATH-500 stays saturated at 0.92–0.97 any-correct)
are in the next section.

## Band + oversampling runs: average success vs the diversity objective (Dec 8 2026)

Two runs from SFT update 45, seed 1, each on its own 4x MI355X pod for 6 h 10 min (2:43–8:52 AM PST, stopped by the clock, not
at a step count):

| run | team score | steps reached | s/step |
|---|---|---|---|
| `s3m_acc_os_s1` (average success, the MARL baseline) | `acc_len` = average success rate of the 4 agents × length discount, no judge | 135 | 149 |
| `s3m_poly_os_s1` (diversity) | `poly_len` = average success rate × distinct approaches among the correct solutions / 4 × length discount | 120 | 163 |

What is new against the runs above:

- **Band:** `DIFFICULTY=1`, training problems with base count 1–2 of 4 (previous section).
- **Dynamic sampling by oversampling** (`OVERSAMPLE=14`, `../verl_s3/oversample_sampler.py`, a custom verl replay buffer, no verl
  patch): each step rolls out 14 problems × 8 teams × 4 agents in one wave, drops the problems where all 8 teams fail or all 8
  succeed, and trains on 8 of the rest (8 × 8 × 4 = 256 agent trajectories as before; 448 rolled out instead of 256). If fewer
  than 8 are left, 2 more problems per missing one are rolled out. `teams/oversample.jsonl` has one line per step (kept, dropped
  low / high, waves).
- **Evaluation every 10 steps on two sets** (`VAL_BATCH=196`, one team per problem): MATH-500 (100) and the 96 held-out Polaris
  problems of the band (`difficulty_index.py val`, `data_source = polaris_heldout`).
- **ROCm:** launch with `PIN=0`; the runtime aborts when `HIP_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` are both set and differ.

Launch (on the pod, in the verl venv): `RUN=s3m_acc_os_s1 MODEL=/workspace/ckpt/sft_r1/update_45 ARM=acc_len GPUS=0,1,2,3 PIN=0
SEED=1 STEPS=200 DIFFICULTY=1 OVERSAMPLE=14 VAL_BATCH=196 RAY_CPUS=64 bash ops/rl_start.sh` (`ARM=poly_len` for the other arm).
Tables: `python3 overnight_report.py` (full output in `../results/s3_math/overnight_dec8_report.md`).

**Held-out Polaris, band (96 problems, one team each).** Each cell is average-success arm / diversity arm. The approach
count of a team is the number of distinct approaches among its correct solutions (0 to 4) as grouped by the training judge
(Qwen3-4B, `JUDGE_STRICT=2`); a team with no correct agent counts 0, so the mean over all teams is below 1 whenever many teams
fail. The conditional columns remove that. For the average-success arm the judge was run afterwards on the saved evaluation
transcripts (`rl_diversity.py` → `rl_div/acc_os_val.jsonl`); the diversity arm's count is the one logged in training. Step 0 is
the same checkpoint in both arms, so its difference is evaluation noise.

| step | team any-correct | correct agents per team (of 4) | distinct correct approaches, all teams | same, teams with 1+ correct | teams with 2+ distinct correct approaches | tokens/agent |
|---|---|---|---|---|---|---|
| 0 | 0.531 / 0.510 | 1.14 / 1.18 | 0.80 / 0.76 | 1.51 / 1.49 | 0.19 / 0.17 | 3142 / 3051 |
| 20 | 0.667 / 0.562 | 1.62 / 1.39 | 0.86 / 0.78 | 1.30 / 1.39 | 0.16 / 0.16 | 4010 / 3708 |
| 40 | 0.740 / 0.542 | 1.72 / 1.31 | 1.04 / 0.71 | 1.41 / 1.31 | 0.19 / 0.15 | 4597 / 3603 |
| 60 | 0.760 / 0.573 | 2.04 / 1.53 | 0.99 / 0.82 | 1.30 / 1.44 | 0.19 / 0.18 | 4834 / 4627 |
| 80 | 0.729 / 0.688 | 1.82 / 1.75 | 1.01 / 1.05 | 1.39 / 1.53 | 0.21 / 0.24 | 4892 / 4286 |
| 100 | 0.740 / 0.771 | 1.88 / 1.90 | 0.95 / 1.05 | 1.28 / 1.36 | 0.18 / 0.21 | 5354 / 4553 |
| 110 | 0.781 / 0.781 | 2.10 / 1.95 | 1.01 / 0.96 | 1.29 / 1.23 | 0.18 / 0.15 | 4981 / 4825 |
| 120 | 0.781 / 0.729 | 2.08 / 1.91 | 0.99 / 0.93 | 1.27 / 1.27 | 0.18 / 0.16 | 4865 / 4774 |
| 130 | 0.823 / – | 2.22 / – | 1.10 / – | 1.34 / – | 0.23 / – | 4956 / – |

Pooled over the evaluations at steps 30–120 and paired by problem, diversity minus average success: any-correct −0.066 ± 0.020
(0.680 against 0.746), agent accuracy −0.058 ± 0.016, teams with 2+ distinct correct approaches −0.016 ± 0.017 (0.181 against
0.197), tokens/agent −539 ± 52. The ± is the standard error over the 96 problems; there is one training seed per arm, so
seed-to-seed variation is not in it.

- Both objectives generalise to held-out problems of the band: team any-correct rises from about 0.52 to 0.73–0.82, correct
  agents per team from about 1.15 to 1.9–2.2.
- The diversity arm is slower: it trails by 0.10–0.19 any-correct at steps 40–60 and is level by steps 100–120 (0.760 against
  0.767 averaged over the three evaluations; agent accuracy 0.479 against 0.505). Its team score is about a third of the
  baseline's (0.09 against 0.25 on the trained-on teams).
- The diversity objective does not produce more distinct correct approaches here. About 18% of teams end with two or more
  distinct correct approaches at step 0 and at step 120, in both arms. Among teams that solve the problem the count falls
  slightly in both (1.5 → 1.27): more agents are correct, in the same way. In training the diversity arm's all-teams count on
  the trained-on teams stays at 0.69–0.77.
- Both arms spend more tokens as they train (held-out: 3,100 → 4,800–5,000 per agent; the share of agents ending inside the
  allowance falls from 0.75 to about 0.4), so the 25% length discount does not hold length down against the accuracy gain.

**MATH-500 (100 problems)** stays near its ceiling in both arms: any-correct 0.86–0.87 → 0.95–0.98, agent accuracy 0.76 →
0.90 (average success, step 120) and 0.88 (diversity). Pooled over steps 30–120 the differences are −0.009 ± 0.008 any-correct,
−0.040 ± 0.010 agent accuracy, −0.001 ± 0.022 teams with 2+ distinct correct approaches (0.403 against 0.404), −484 ± 42
tokens/agent. At step 120 alone the diversity arm has more such teams (0.42 against 0.34; 0.49 and 0.46 at step 0).

**Oversampling in practice.** All-fail problems are rare in the band (3.0% and 4.4% of the problems rolled out). All-succeed
problems grow as the policy improves, so the band drifts easy: 17.6% → 49.3% of the rolled-out problems in the average-success
arm (39.3% overall) and 13.2% → 33.4% in the diversity arm (22.7% overall). From step 40 the average-success arm needs a second
wave in more than half of the steps (16–18 problems rolled out per step instead of 14), which is most of why its step time is
149 s instead of the 133 s of the first 20 steps. On the rolled-out training problems its any-correct goes 0.58 → 0.80; on the
8 kept per step it stays at 0.53–0.64 by construction. A longer run needs either a larger `OVERSAMPLE` or a harder band
(for example base count 0–1) once the all-succeed share passes about a third.

**The filter was too strict for these two arms.** It dropped every problem where all 8 teams had a correct agent, but in
97% (average success) and 100% (polychromic) of those problems the arm's own score still differed between teams (mean agent
accuracy 0.75), and they are the problems where the diversity term is most active (some team has two or more distinct correct
approaches in 92–98% of problems with agent pass rate above 0.8, against 20–34% below 0.2). That filter is right only for the
any-correct reward. Since Dec 8 the default is `FILTER_METRIC=own_score`: a problem is dropped only when the arm's team score
before the length discount is identical for its 8 teams, i.e. when length would be the only source of advantage (`any_len`:
all teams succeed or all fail; `acc_len`: the same number of correct agents in every team; `poly_len`: in practice all teams
fail). This matters most for normal MARL: `team_grpo` divides by the standard deviation over the 8 teams, so a problem every
team solves gets full-size advantages from length alone, and in the unfiltered `any_len` run above that was 20% of the training
problems. On all of Polaris the own-score filter would drop 32–44% of the problems for `any_len` and 11–20% for `acc_len` /
`poly_len`. `FILTER_METRIC=any_correct` reproduces the Dec 8 runs; `HELDOUT=all` evaluates on all 300 held-out Polaris problems
(their base counts are in the index, `heldout_counts`). Not yet run on a pod. The next batch that uses it, with a run guide, is in
`NEXT_BATCH.md`; `rl_report.py` prints the tables for any set of runs.

Checkpoints (HF format, local only): `~/models/s3math_rl/s3m_acc_os_s1_step{60,110,120}` and `s3m_poly_os_s1_step{50,100,110}`;
logs and transcripts in `~/models/s3math_rl/logs/<run>/`. The later checkpoints on the pods (steps 130 and 120) were not pulled.
On Hugging Face (`yandabao/s3-diversity-marl`): `math/rl/band_acc_len_step{110,120}` and `math/rl/band_poly_len_step110`; unlike the
earlier math RL checkpoints these keep the base model's 15 `mtp.*` tensors.

## Tracked results

`runs/` is not tracked. The small outputs behind the tables above are copied to `../results/s3_math/`:

| path | content |
|---|---|
| `evals/<model>/*_summary.txt` | evaluation summaries of the base model, the SFT checkpoints and the exported RL checkpoints |
| `runs/<run>/run.env` | the settings each RL run was started with |
| `rl_div/*_val.jsonl` | the 4B training judge's approach clusters per evaluation team (`rl_diversity.py`) |
| `rl_div/*_audit.jsonl` | the DeepSeek audit per evaluation team (`rl_diversity_audit.py`) |
| `runs/s3m_{acc,poly}_os_s1/{val_teams,oversample}.jsonl` | Dec 8 runs: every evaluation team, and what each step rolled out / dropped / kept |
| `overnight_dec8_report.md` | Dec 8 runs: all tables of `overnight_report.py` |
| `rl_curves/{train,val}.json` | per-step curves of both arms (`rl_curves.py`), and `index.html`, the page that plots them |

The curves are published as a private page: https://claude.ai/artifact/Ao9F9NrUC5JgVq34kup33T. Training and evaluation transcripts
and the exported checkpoints are local only (`~/models/s3math_rl/`).

`data/polaris_sft.jsonl` and `data/rl/train.parquet` are not tracked either (23 MB); `prep_data.py` rebuilds them with the same
fixed-seed split.
