# Next batch of math RL runs (planned Dec 8 2026, revised Dec 9, not yet run)

Three arms that differ only in the team reward, plus one that repeats the diversity arm with the earlier advantage, trained on
all of Polaris with the same sampling rule, from the same SFT
checkpoint. Background and all earlier results: `README.md` in this folder and the repository's top-level `README.md`.

## The question

Does a reward for distinct approaches (the polychromic objective of Poly-EPO, applied to a team) give teams that are more
diverse or more accurate than multi-agent RL without it, on held-out math problems?

The earlier runs cannot answer this, for three reasons:

- **The any-success baseline was handicapped** (Dec 5–6). The advantage is the team score standardised over a problem's 8
  teams. When all 8 teams solve a problem, the only difference left is the length discount, and the standardisation scales it
  up to a full-size advantage. That was 20% of the training problems of that run; another 15% had no correct team and no
  gradient. The run got shorter and less accurate. The diversity arm had almost no such problems. This batch removes the
  cause twice: such problems are filtered out, and the advantage is no longer divided by the standard deviation.
- **The average-success baseline was only run with a filter that was too strict** (Dec 8). The filter dropped every problem
  where all 8 teams had a correct agent. In 97–100% of those problems the arm's own score still differed between teams, and
  they are the problems where the diversity term is most active.
- **Reward and sampling changed together** between those runs, so we cannot say whether any-success collapsed because of the
  reward or because of the length-only problems.

## The four arms

| run name | `ARM` | team score before the length discount | role |
|---|---|---|---|
| `s3m_any_f1` | `any_len` | 1 if any of the 4 agents is correct | normal MARL, the standard reward |
| `s3m_acc_f1` | `acc_len` | share of the 4 agents that are correct | average success: the diversity objective without its diversity term |
| `s3m_poly_f1` | `poly_len` | share correct × distinct approaches among all four solutions / 4 | diversity (polychromic) |
| `s3m_polystd_f1` | `poly_len`, with `OBJECTIVE=team_grpo` | the same | diversity with the advantage divided by the standard deviation: tests the normalisation |

Every score is multiplied by the same length discount, `1 − 0.25 × share of the team's token allowance used`.

Two things changed on Dec 9 to match Poly-EPO (both are now the defaults of `ops/rl_start.sh`):

- **Diversity count (`DIV_COUNT=all`):** an approach counts whether or not its answer is correct; only solutions the judge
  marks as degenerate (no mathematical work) are left out. Up to Dec 8 only the approaches of correct solutions counted.
  A team with no correct agent still scores 0, because the count is multiplied by the share correct.
- **Advantage (`OBJECTIVE=team_mean`), in every arm:** a team's advantage is its score minus the mean score of the
  problem's 8 teams. Up to Dec 8 it was also divided by their standard deviation. Without the division a problem whose
  teams score nearly the same contributes a small gradient, and the three arms' advantages differ in overall size (the
  optimiser, Adam with gradient clipping, is insensitive to that overall size). Hard problems also weigh less: replayed on
  the Dec 8 logs, their share of the diversity arm's gradient weight falls from 30% to 18%. The fourth arm keeps the
  division so that we can see whether this matters; the filter already removes the length-only problems in both.

The rest is ours, not Poly-EPO's: fixed teams of 4 agents that message each other, one advantage per team, the length
discount, the filter below, and a local judge (Qwen3-4B-Instruct; Poly-EPO used Gemini 2.0 Flash, which has been retired).

## Settings, identical for all arms

- **Model:** Qwen3.5-4B-Base after SFT, `math/sft/update_45` in https://huggingface.co/yandabao/s3-diversity-marl.
- **Training problems:** all of Polaris (`data/rl/train.parquet`, 45,291 problems). No difficulty band.
- **Batch:** each step rolls out 16 problems × 8 teams × 4 agents and trains on 8 problems (256 agent trajectories), in two
  gradient updates of 4 problems. This is the batch of every run up to Dec 8. The time budget is about 6–8 hours per run on
  one node; if the measured step time does not allow that, change the batch as described under "Step time and batch size".
- **Filter (`FILTER_METRIC=own_score`, the default):** a problem is dropped when the arm's score before the length discount
  is the same for all 8 teams, so that length is never the only source of advantage. For `any_len` that means all teams
  succeed or all fail; for `acc_len`, the same number of correct agents in every team; for `poly_len`, in practice all teams
  fail. If fewer than 8 problems are left, the sampler rolls out more.
- **Judge on in every arm (`JUDGE=1`):** the two baselines do not use the judge in their reward, but with it on every arm logs
  the same approach count and pays the same judge time.
- **Length:** 200 steps, learning rate 1e-6, seed 1.
- **Evaluation every 20 steps** (and before training) on MATH-500 (100 problems) and all 300 held-out Polaris problems, one
  team each.

Expected drop rates, from replaying the filter on earlier logs: 32–44% of the rolled-out problems for normal MARL, 11–20% for
the other two (replayed with the old diversity count; the new one can only make ties rarer). Normal MARL will therefore need
a second rollout wave in some steps; the other two almost never.

## How to run one arm

The runs are planned on one node of 8x B200 per arm (CUDA). The scripts assume it is reachable as `ssh HOST`, with
`/workspace` writable and one of the vLLM images named at the top of `ops/pod_setup.sh`. The runs so far used 4x MI355X (ROCm) and, earlier, RTX PRO 6000 and B300 (CUDA); the platform
is detected automatically. The launcher was written for cards of 96 GB or more; see the notes at the top of `ops/rl_start.sh` for smaller ones
(the judge then goes on a spare GPU). `/workspace/ckpt` needs about 100 GB (one trainer checkpoint is 57 GB and only the latest is kept).

1. **Bring-up, from your machine, in `sync_comm/s3_math`:**

       bash ops/rl_bringup.sh HOST

   It pushes the code, installs the packages, downloads the base and judge models, builds the verl 0.9.1 environment with our
   patches, and downloads the SFT checkpoint from Hugging Face. It must end with `BRINGUP_DONE`; the logs are
   `/workspace/logs/{pod,rl}_setup.log` on the machine.

2. **Start the run and its watchdog, on the machine:**

       . /workspace/s3verl/venv/bin/activate; cd /workspace/sync_comm/s3_math
       export RUN=s3m_any_f1 ARM=any_len        # or s3m_acc_f1 / acc_len, s3m_poly_f1 / poly_len
       # fourth arm: export RUN=s3m_polystd_f1 ARM=poly_len OBJECTIVE=team_grpo
       ( MODEL=/workspace/ckpt/sft_r1/update_45 GPUS=0,1,2,3,4,5,6,7 SEED=1 STEPS=200 \
         PROMPTS=8 MINI=4 OVERSAMPLE=16 JUDGE=1 \
         HELDOUT=all VAL_BATCH=400 TEST_FREQ=20 SAVE_FREQ=20 RAY_CPUS=64 \
         setsid nohup bash ops/rl_start.sh > /workspace/logs/rl_start_$RUN.log 2>&1 < /dev/null & )
       ( FINAL=200 setsid nohup bash ops/rl_watchdog.sh > /workspace/logs/watchdog_$RUN.log 2>&1 < /dev/null & )

   On ROCm (MI355X) add `PIN=0` when the run owns every GPU of the machine. Set `RAY_CPUS` to the number of CPU
   cores you have (default 28). The watchdog restarts the run from its latest checkpoint if the trainer dies or stalls.
   The settings are written to `/workspace/ckpt/$RUN/run.env` on the first start and reused on every restart; to change a
   setting, remove that directory and start again.

3. **Check the start** (`tail -f /workspace/ckpt/$RUN/train.log`). The step-0 evaluation comes first, then step 1.

   - `/workspace/ckpt/$RUN/run.env` contains `OBJECTIVE=team_mean` (`team_grpo` in the fourth arm) `DIV_COUNT=all PROMPTS=8 MINI=4 OVERSAMPLE=16`, and on
     B200 `PLAT=cuda GPU_UTIL=0.50 JUDGE_UTIL=0.18` (the launcher sets the memory split from the card size: rollout engine
     about 92 GB, judge about 32 GB, and the trainer peaked at 32 GB per card on B300).
   - `teams/oversample.jsonl`, first line: `"metric": "own_score"`, `"rolled": 16` or more, 8 entries in `"kept"`.
   - `teams/train_teams.jsonl`, any line: `"objective": "team_mean"`, `"div_count": "all"`, and `team_adv` equal to
     `team_reward` minus `loo_baseline` (the group mean). In the fourth arm the objective is `team_grpo` and `team_adv` is
     that difference divided by the standard deviation of the 8 teams' rewards.
   - Step-0 evaluation is the SFT checkpoint in every arm: team any-correct about 0.86–0.94 on MATH-500 and about 0.5 on the
     300 held-out problems. The arms should agree within about ±0.05.
   - Step time: see "Step time and batch size" below before starting the other arms.

4. **Pull results, from your machine** (any time; it exports the latest checkpoint as a Hugging Face model directory and
   copies it with the logs and transcripts):

       AT=now HOST=HOST RUNS="s3m_any_f1" DEST=~/models/s3math_rl bash ops/rl_rescue.sh

   Only the latest trainer checkpoint is kept on the machine, so run this once after step 100 as well if you want that
   checkpoint, and again at the end.

5. **Tables:**

       python3 rl_report.py s3m_any_f1:"normal MARL" s3m_acc_f1:"average success" s3m_poly_f1:diversity \
           s3m_polystd_f1:"diversity, standardised"

   It prints the sampling statistics, the training curves, and the evaluation side by side on MATH-500, on all held-out
   Polaris problems and on three difficulty strata of them, with paired differences between the arms.

## Step time and batch size

**The time figures in this guide are estimates and may be wrong.** Nothing has been run on B200, on 8 GPUs, or with this
exact configuration. They are extrapolated from one run on 4x B300 with the same batch and no oversampling: 173 s per step
(`timing_s/gen` 60, `timing_s/old_log_prob` 15, `timing_s/update_actor` 87, `timing_s/update_weights` 9). The extrapolation
assumes that with twice the GPUs the update and log-prob pass halve and the rollout stays the same, which gives about 120 s
per step and 6.5–7.5 hours for 200 steps, eleven evaluations of 400 teams and the start-up. A B200 may be slower than a
B300, the rollout now carries twice the problems, and the arms get faster or slower as their outputs get shorter or longer,
so treat this as a guess and trust what you measure.

Start one arm first. `train.log` prints the four timings above and `timing_s/step` every step; average steps 2–6 and
multiply by 200, plus about half an hour for evaluations and start-up.

- **Inside about 6–8 hours:** start the other arms with the same command.
- **Clearly outside:** choose the batch yourself. What must hold:
  - 200 steps in every arm, and the same batch in every arm.
  - `MINI` is half of `PROMPTS` (two gradient updates per step) and `OVERSAMPLE` is twice `PROMPTS`.
  - `PROMPTS` is the number of problems trained on per step; each brings 8 teams of 4 agents, so 32 trajectories.
  - To change it, stop the run, remove `/workspace/ckpt/$RUN`, and start again: a run reads its settings from `run.env`.
  - Tell us the batch you used and the step times you saw.

For scale, under the same assumptions: `PROMPTS=6 MINI=3 OVERSAMPLE=12` is about 15% faster per step, and `PROMPTS=16 MINI=8
OVERSAMPLE=32` roughly doubles the time. On CUDA the update and the log-prob pass take time in proportion to the problems
trained on; the rollout took about a minute whatever the batch. Memory is not expected to be the limit: the launcher gives
the rollout engine about 92 GB and the judge about 32 GB of each 183 GB card, and the trainer peaked at 32 GB per card on
B300. That split is also untested on B200; if a process fails to start for lack of memory, `GPU_UTIL` and `JUDGE_UTIL` are
the fractions to change.

## What to look at

1. **Normal MARL, with the length-only problems removed.** Tokens per agent, agent accuracy and the share of solved teams
   with all four agents correct, from step 0 to 200. If it still gets shorter and less accurate, the reward itself causes the
   collapse; if it holds, the unfiltered problems did.
2. **Diversity against average success.** This comparison isolates the diversity term. The training reward now counts all
   approaches, but the outcome we report is still the diversity of correct solutions. Main columns: teams with two or more
   distinct correct approaches, and team any-correct, on held-out Polaris, at steps 100–200. On Dec 8 there was no difference
   up to step 120.
3. **Diversity against normal MARL.** The comparison with the standard reward.
4. **Diversity with and without the standardised advantage** (`s3m_poly_f1` against `s3m_polystd_f1`). Look first at the
   hard stratum, where standardising gives a rare success more weight, and at tokens per agent.
5. **By difficulty.** The hard stratum (problems no base-model agent solved) is the nearest thing we have to an
   out-of-distribution test in math.

Report differences with the paired standard error the script prints, and remember it covers evaluation noise only: this is
one seed per arm.

## After these runs

In this order, same settings:

1. Seed 2 of the first three arms (`SEED=2`, names `s3m_*_f2`).
2. Diversity with dynamic sampling on the diversity bonus as well: also drop problems where no team has two distinct correct
   approaches (about 40% of problems). This needs a small change to the filter metric; it is not implemented.
3. No-communication controls at matched compute: single-agent GRPO scored by pass@4, and Poly-EPO without the message board.

## Status of the code

`FILTER_METRIC=own_score`, `JUDGE=1` for the baselines, `HELDOUT=all` and `rl_report.py` were written on Dec 8 after the last
runs, `OBJECTIVE=team_mean` and `DIV_COUNT=all` on Dec 9, and no run has used 8 GPUs or a B200 with this
launcher. They are checked locally (syntax, the evaluation set, the report on the earlier logs) but have not been run on a
machine, so watch the first run through step 1 before starting the others. `OBJECTIVE=team_grpo DIV_COUNT=correct
FILTER_METRIC=any_correct DIFFICULTY=1 OVERSAMPLE=14` on 4 GPUs, without `PROMPTS`, `MINI`, `JUDGE` and `HELDOUT`,
reproduces the Dec 8 runs.
