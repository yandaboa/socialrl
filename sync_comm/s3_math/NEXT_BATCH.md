# Next batch of math RL runs (planned Dec 8 2026, revised that evening, not yet run)

Three team arms that differ only in the team reward, one that repeats the diversity arm with the earlier advantage, and a
single-agent baseline. The team arms train on all of Polaris with the same sampling rule from the same SFT checkpoint; the
single-agent baseline trains the base model on the same problems with the same budget. Every arm is then evaluated at six
checkpoints with pass@K and approach diversity on held-out Polaris, AIME25, BeyondAIME and Minerva. Background and all
earlier results: `README.md` in this folder and the repository's top-level `README.md`.

## The question

Does a reward for distinct approaches (the polychromic objective of Poly-EPO, applied to a team) give teams that are more
diverse or more accurate than multi-agent RL without it, on held-out math problems?

And the control that question needs: **does a team of 4 beat pass@4 of a single model trained without teams?** Four
independent samples of one model are already a strong "team". Before any RL, on the 300 held-out Polaris problems, at least
one of four agents is correct in 0.640 of problems for the base model working alone, against 0.517 for the SFT model working
as a team (0.97 against 0.92 on MATH-500). A multi-agent result only counts if the trained teams beat the trained single
model at the same number of agents.

The earlier runs cannot answer the first question, for three reasons:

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

## The five arms

| run name | `ARM` | start model | score before the length discount | role |
|---|---|---|---|---|
| `s3m_any_f1` | `any_len` | SFT | 1 if any of the 4 agents is correct | normal MARL, the standard reward |
| `s3m_acc_f1` | `acc_len` | SFT | share of the 4 agents that are correct | average success: the diversity objective without its diversity term |
| `s3m_poly_f1` | `poly_len` | SFT | share correct × distinct approaches among all four solutions / 4 | diversity (polychromic), the flagship arm |
| `s3m_polystd_f1` | `poly_len`, with `OBJECTIVE=team_grpo` | SFT | the same | diversity with the advantage divided by the standard deviation: tests the normalisation |
| `s3m_solo_f1` | `solo_len` | base | 1 if this sample's answer is correct | single-agent baseline (Dr. GRPO), no message board |

Every score is multiplied by the same length discount, `1 − 0.25 × share of the token allowance used` (the team's allowance
in the team arms, the agent's own in the single-agent arm).

### The single-agent baseline (`s3m_solo_f1`)

- **Model:** Qwen3.5-4B-Base, not the SFT checkpoint. SFT only ever showed the model the message-board prompt; without the
  tools the SFT model ends its answer on its own in 8% of histories and otherwise runs to its allowance, so it would be a
  weak single-agent start. The base model working alone is the stronger and more natural baseline.
- **Harness:** the same problem prompt without the message tools, the same 6,144-token allowance, the same final-answer
  request, the same 128-token pieces.
- **Samples:** 32 independent samples per problem, the same number of trajectories as 8 teams of 4. Each step rolls out 16
  problems and trains on 8, as in the team arms.
- **Reward and advantage:** a sample's score is its own correctness × its own length discount; its advantage is that score
  minus the mean over the problem's 32 samples, with no division by the standard deviation. This is Dr. GRPO, and the
  single-agent counterpart of `OBJECTIVE=team_mean`.
- **Filter:** the same rule (`FILTER_METRIC=own_score`): a problem is dropped when all 32 samples are right or all are wrong.
- **Everything else is identical:** 200 steps, learning rate 1e-6, clipping, seed, problem order, evaluation schedule.
- **In the code** this is a "team" of one agent with 32 teams per problem (`NO_COMM=1 TEAM_N=1 TEAMS_PER=32`, set by
  `ARM=solo_len`), so the trainer is unchanged. The judge is off in training; it is not needed for the reward and one
  solution cannot be clustered. Its in-training evaluation is one sample per problem, i.e. pass@1.

Two things changed on the evening of Dec 8 to match Poly-EPO (both are now the defaults of `ops/rl_start.sh`):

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

- **Model:** Qwen3.5-4B-Base after SFT, `math/sft/update_45` in https://huggingface.co/yandabao/s3-diversity-marl (the
  single-agent arm: the base model, `math/base` in the same repository).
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
  team each. This is the cheap training curve.
- **Checkpoints kept at steps 40, 80, 120, 160 and 200** for the pass@K evaluation below (`ops/rl_keep.sh`).

Expected drop rates, from replaying the filter on earlier logs: 32–44% of the rolled-out problems for normal MARL, 11–20% for
the other two (replayed with the old diversity count; the new one can only make ties rarer). Normal MARL will therefore need
a second rollout wave in some steps; the other two almost never.

## How to run one arm

The runs are planned on one node of 8x B200 per arm (CUDA). The scripts assume it is reachable as `ssh HOST`, with
`/workspace` writable and one of the vLLM images named at the top of `ops/pod_setup.sh`. The runs so far used 4x MI355X (ROCm) and, earlier, RTX PRO 6000 and B300 (CUDA); the platform
is detected automatically. The launcher was written for cards of 96 GB or more; see the notes at the top of `ops/rl_start.sh` for smaller ones
(the judge then goes on a spare GPU). `/workspace` needs about 200 GB per run: one trainer checkpoint is 57 GB and only the
latest is kept (two exist briefly while a new one is written), the five kept checkpoints are about 9 GB each, and the
evaluation transcripts a few GB.

1. **Bring-up, from your machine, in `sync_comm/s3_math`:**

       bash ops/rl_bringup.sh HOST

   It pushes the code, installs the packages, downloads the base and judge models, builds the verl 0.9.1 environment with our
   patches, and downloads the SFT checkpoint from Hugging Face. It must end with `BRINGUP_DONE`; the logs are
   `/workspace/logs/{pod,rl}_setup.log` on the machine.

   The single-agent arm, and the step-0 evaluation of the base model, need our copy of the base model (it has the
   `generation_config.json` with both end-of-turn tokens). On the machine:

       . /workspace/s3verl/venv/bin/activate; export HF_HOME=/workspace/hf_cache
       hf download yandabao/s3-diversity-marl --include 'math/base/*' --local-dir /workspace/dl && mv /workspace/dl/math/base /workspace/ckpt/base

2. **Start the run, its watchdog and the checkpoint keeper, on the machine:**

       . /workspace/s3verl/venv/bin/activate; cd /workspace/sync_comm/s3_math
       export RUN=s3m_any_f1 ARM=any_len START=/workspace/ckpt/sft_r1/update_45     # or s3m_acc_f1 / acc_len, s3m_poly_f1 / poly_len
       # fourth arm: export RUN=s3m_polystd_f1 ARM=poly_len OBJECTIVE=team_grpo START=/workspace/ckpt/sft_r1/update_45
       # fifth arm:  export RUN=s3m_solo_f1 ARM=solo_len START=/workspace/ckpt/base
       ( MODEL=$START GPUS=0,1,2,3,4,5,6,7 SEED=1 STEPS=200 \
         PROMPTS=8 MINI=4 OVERSAMPLE=16 JUDGE=1 \
         HELDOUT=all VAL_BATCH=400 TEST_FREQ=20 SAVE_FREQ=20 RAY_CPUS=64 \
         setsid nohup bash ops/rl_start.sh > /workspace/logs/rl_start_$RUN.log 2>&1 < /dev/null & )
       ( FINAL=200 setsid nohup bash ops/rl_watchdog.sh > /workspace/logs/watchdog_$RUN.log 2>&1 < /dev/null & )
       ( BASE=$START setsid nohup bash ops/rl_keep.sh > /workspace/logs/keep_$RUN.log 2>&1 < /dev/null & )

   Use a fresh shell per arm, so that `OBJECTIVE` and `START` of another arm are not inherited. `JUDGE=1` is ignored by the
   single-agent arm. The keeper writes `/workspace/export/${RUN}_step{40,80,120,160,200}` as the run passes those steps; check
   `/workspace/logs/keep_$RUN.log` after step 40. Without it only the last checkpoint survives.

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
   - Step-0 evaluation is the SFT checkpoint in every team arm: team any-correct about 0.86–0.94 on MATH-500 and about 0.5 on
     the 300 held-out problems. The arms should agree within about ±0.05.
   - Single-agent arm: `run.env` contains `TEAM_SCORE=any_len NO_COMM=1 TEAM_N=1 TEAMS_PER=32 JUDGE=0`; every line of
     `teams/train_teams.jsonl` is one sample (`"teams_per_problem": 32`, `"sends": 0.0`), with `team_adv` equal to
     `team_reward` minus `loo_baseline`. Its step-0 evaluation is one base-model sample per problem: accuracy about 0.84 on
     MATH-500 and about 0.39 on the held-out problems.
   - Step time: see "Step time and batch size" below before starting the other arms.

4. **Pull results, from your machine** (any time; it exports the latest checkpoint as a Hugging Face model directory and
   copies it with the logs and transcripts):

       AT=now HOST=HOST RUNS="s3m_any_f1" DEST=~/models/s3math_rl bash ops/rl_rescue.sh

   The checkpoints kept by `ops/rl_keep.sh` stay on the machine under `/workspace/export`; evaluate them there (next
   section) and copy the ones you want with `rsync` or `tar` over ssh.

5. **Tables:**

       python3 rl_report.py s3m_any_f1:"normal MARL" s3m_acc_f1:"average success" s3m_poly_f1:diversity \
           s3m_polystd_f1:"diversity, standardised"

   It prints the sampling statistics, the training curves, and the evaluation side by side on MATH-500, on all held-out
   Polaris problems and on three difficulty strata of them, with paired differences between the arms.

## Evaluation: pass@K and approach diversity at six checkpoints

The in-training evaluation is one team per problem. This one is the evaluation the comparison rests on. Run it on the
training machine once the run has finished (the GPUs must be free).

**What is evaluated**

- **Checkpoints:** steps 0, 40, 80, 120, 160 and 200 of every arm. Step 0 is the start model, evaluated once and shared: the
  SFT checkpoint in team mode for the four team arms, the base model in single-agent mode for the fifth.
- **Problems, all held out from training:** the 300 held-out Polaris problems (`data/polaris_test.jsonl`), AIME25 (30),
  BeyondAIME (100) and Minerva (272). The last three are the sets Poly-EPO reports; `prep_eval_sets.py` downloads them
  from Hugging Face on first use.
- **Samples:** 16 independent teams of 4 per problem in the team arms, 64 independent samples per problem in the
  single-agent arm. Temperature 1.0, the training prompt and allowance.

**What is reported** (`passk.py`; definitions at the top of that file)

1. **pass@K for K = 4, 8, 16, 32, 64 agents.** For a team arm that is 1, 2, 4, 8 and 16 teams: the chance that at least
   one of them contains a correct agent, averaged over every choice of that many of the 16 teams. For the single-agent
   arm it is the chance that at least one of K independent samples is correct, also for K = 1 and 2. The comparison is at
   equal K: one team against pass@4 of the single-agent model, two teams against pass@8, and so on.
2. **Diversity of approaches**, per group of four solutions (a team, or four independent samples), by the training judge:
   - distinct approaches among all four solutions, right or wrong;
   - distinct approaches among the correct solutions, over teams with at least one correct agent;
   - the share of teams with two or more distinct correct approaches.
3. **Also in the table:** agent accuracy, messages sent per agent, tokens per agent. A team and four independent samples
   do not use the same number of tokens, so read pass@K next to the token column.
4. **Held-out Polaris by difficulty:** the same columns on the three strata (no, one or two, three or four of 4 base-model
   agents correct).

**Commands, on the machine, in `sync_comm/s3_math`**

    # step 0, once per start model
    bash ops/passk.sh /workspace/ckpt/sft_r1/update_45 sft_step0  "0 1 2 3 4 5 6 7" team
    bash ops/passk.sh /workspace/ckpt/base             base_step0 "0 1 2 3 4 5 6 7" solo
    # every kept checkpoint of a run (team arms: team; s3m_solo_f1: solo)
    for s in 40 80 120 160 200; do
      bash ops/passk.sh /workspace/export/${RUN}_step$s ${RUN}_step$s "0 1 2 3 4 5 6 7" team
    done
    # all results so far as one table
    python3 passk.py --table /workspace/runs/passk

Each call serves the checkpoint and a judge replica on every listed GPU, generates, judges, prints its table and stops
the servers. Results are in `/workspace/runs/passk/<tag>/`: `<set>_passk.json` (the numbers, with per-problem counts for
paired comparisons between arms) and `<set>.jsonl` (the solutions). A rerun with the same tag continues where it stopped.
**Send back the `*_passk.json` files of every checkpoint**; they are small.

**Cost: an estimate that may be wrong.** One checkpoint is 702 problems × 16 teams × 4 agents, about 45,000 agent runs and
11,000 judge calls. Extrapolated from training rollouts, that is roughly 1 hour on 8x B200, so about 5 hours per arm for
its five checkpoints and about 27 hours for everything. That is close to the training time of the whole batch. The first
call prints the seconds each set took; multiply out before starting the rest.

If it is clearly too expensive, reduce in this order and tell us what you used:

1. Keep 16 teams at steps 0, 120 and 200, and use 4 teams (pass@4, 8 and 16 only) at steps 40, 80 and 160: pass `4` as
   the fifth argument of `ops/passk.sh`.
2. Use 8 teams (up to pass@32) everywhere.

Do not drop checkpoints, sets or arms: every arm needs the same sets at steps from throughout training, and the same
number of teams at a given step in every arm.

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
6. **Teams against the single-agent model, from the pass@K tables.** One trained team against pass@4 of the trained
   single-agent model, at the same step and on the same set; then the whole curve to K = 64. If the diversity arm's
   teams cover more approaches, its pass@K should keep rising with K where the single-agent model and normal MARL
   flatten. Also compare distinct correct approaches per group of four: a team against four independent samples.
7. **Across checkpoints.** Whether a gap is there from early on, opens late, or closes; one final number hides that.

Report differences with the paired standard error the script prints, and remember it covers evaluation noise only: this is
one seed per arm.

## After these runs

In this order, same settings:

1. Seed 2 of the first three arms (`SEED=2`, names `s3m_*_f2`).
2. Diversity with dynamic sampling on the diversity bonus as well: also drop problems where no team has two distinct correct
   approaches (about 40% of problems). This needs a small change to the filter metric; it is not implemented.
3. Poly-EPO without the message board (the diversity counterpart of the single-agent arm), and the single-agent arm
   started from the SFT checkpoint.

## Status of the code

`FILTER_METRIC=own_score`, `JUDGE=1` for the baselines, `HELDOUT=all` and `rl_report.py` were written on Dec 8 after the last
runs, `OBJECTIVE=team_mean` and `DIV_COUNT=all` that evening, and no run has used 8 GPUs or a B200 with this
launcher. They are checked locally (syntax, the evaluation set, the report on the earlier logs) but have not been run on a
machine, so watch the first run through step 1 before starting the others.

Written later the same evening: `ARM=solo_len`, `ops/rl_keep.sh`, `ops/passk.sh`, `passk.py` and `prep_eval_sets.py`. These
were run on Dec 9 on 4x MI355X (ROCm), not on B200 or CUDA, and no problem was found:

- **Single-agent arm:** two steps from the base model with the start command above (`STEPS=2`). Each step rolled 16
  problems × 32 samples and trained on 8; a sample's reward was its correctness × its length discount and its advantage the
  reward minus the mean of its problem's 32; the filter dropped a problem where all 32 were wrong; no messages were sent. A
  step took 118 s. Step-0 evaluation: 0.85 on MATH-500 and 0.34 on held-out Polaris (pass@1, one sample per problem).
- **Keeper:** exported both steps as Hugging Face directories while that run was live (`KEEP="1 2"`).
- **`ops/passk.sh`:** end to end in both modes, 2 teams per problem, one GPU per checkpoint: four team checkpoints on
  MATH-500, held-out Polaris and AIME25, and the base model in `solo` mode. No judge failures in 3,580 teams. A trained
  team checkpoint took about 2.8 GPU-seconds per team without speculative decoding, which puts the full evaluation of one
  checkpoint (702 problems × 16 teams) near 9 GPU-hours, in line with the estimate above; B200 will differ.
- `passk.py` also reproduces the known step-0 numbers from the Dec 5 evaluation files (0.640 and 0.517) and its pass@K
  formula matches brute-force enumeration.

On a new machine still watch step 1 of the first run, and try the evaluation on a small set first, for example
`bash ops/passk.sh /workspace/ckpt/sft_r1/update_45 try "0 1" team 2 "aime25:30"`. `rl_report.py` has not been adapted to
the single-agent arm; use the pass@K table for it. Minerva answers are graded with the same checker as everything else
(`math_verify`), which is strict on numerical answers; it is the same for every arm. `OBJECTIVE=team_grpo DIV_COUNT=correct
FILTER_METRIC=any_correct DIFFICULTY=1 OVERSAMPLE=14` on 4 GPUs, without `PROMPTS`, `MINI`, `JUDGE` and `HELDOUT`,
reproduces the Dec 8 runs.
