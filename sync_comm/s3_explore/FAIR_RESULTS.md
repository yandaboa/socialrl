# Results: polychromic vs diverse with one diversity count (fair-count rerun)

Run Dec 1 2026, 4:30–8:50 PM PST, on one 6x MI355X pod (`yanda-mi355x-6a`). This follows `RL_RESULTS.md`, where the two diversity
objectives counted different things: `poly` counted distinct dead ends the team stood in, `div` counted distinct strategies
completed with success. Here both use `div`'s count (`DIVERSITY=strategies`): distinct arithmetic families completed with an exit
in setting B, distinct exits reached in setting A. The objectives now differ only in form:

- `poly` = (mean over explorers of success) × (count / max count) × token discount
- `div` = (0.5 × any explorer succeeds + 0.5 × count / max count) × token discount

Everything else is as in the morning runs: 8 trees x 8 teams x 4 explorers per step, learning rate 4e-6, the s³ token cost in both
objectives, evaluation on 32 held-out trees x 6 seeds = 192 team attempts per cell. Two training seeds per objective and setting.

## The main comparison: diversity objectives against normal MARL, out of distribution

Every policy below was trained where easy solutions are plentiful and is tested where some of the paths that worked in training
are gone. Team success (%), 192 held-out attempts per cell; two numbers are two training seeds. Normal MARL rows are the
morning's runs (its score has no diversity term, so it was not rerun).

| Trained on → tested on | SFT start | Normal MARL | `poly` | `div` |
|---|---|---|---|---|
| A, every dead end an exit → one exit | 97.9 | 33.9 / 0.0 | 86.5 / 76.0 | 39.1 / 64.1 |
| A, 6 of 9 dead ends exits → one exit | 97.9 | 84.4 | 96.4 / 97.4 | 86.5 / 93.8 |
| B, all exits open → no exit behind the easy family | 46.4 (45.8 rebuilt) | 70.3 | 100.0 / 99.5 | 98.4 / 100.0 |
| B, all exits open → one exit | 51.0 (44.3 rebuilt) | 14.6 | 69.8 / 69.8 | 50.5 / 71.9 |

Setting A is at allowance 4,000 and setting B at 3,000. In setting A with every dead end an exit, `poly` and `div` count the
same thing; in the other rows both use the shared count of this rerun.

- **In every row both diversity objectives are at or above normal MARL, in every seed**, except `div` seed 1 against normal MARL
  seed 1 in the first row (39.1 vs 33.9, not separable).
- **Setting B is where diversity adds something the start did not have.** Normal MARL improves one hard family and loses the
  other two competences, so it gains with the easy family blocked (70.3) and falls far below its start with one exit (14.6).
  The diversity objectives learn all three families and gain on both tests.
- **Setting A is preservation, not gain.** The start already spreads out; normal MARL destroys that (one explorer walks, or
  nobody does) and the diversity objectives keep most or all of it.
- **Weakest part of this comparison: the normal-MARL baseline has one seed in setting B and in the 6-of-9 variant,** and in
  setting B it started from the morning's SFT checkpoint, not the rebuilt one the diversity runs started from.

## Summary: `poly` against `div` with one count

1. **In setting B the two objectives are now equivalent, and both work.** With no exit behind the easy family: `poly` 100.0% and
   99.5% (seeds 1, 2), `div` 98.4% and 100.0%, against 45.8% for the SFT checkpoint they start from. Both learn the hard families:
   the share of explorers that get through a modular-arithmetic branch goes from 0.56 to 0.97–0.99 and through a multiplication
   branch from 0.28 to 0.96–0.99, in all four runs.
2. **The morning's "`div` generalizes in setting B and `poly` does not" was a result about the count, not about the objective.**
   `poly` with the dead-end count stayed at its start (45.8% with no easy exit, multiplication 0.19). `poly` with the family count
   reaches 100%. Counting distinct ways of solving the problem is what made the hard families worth learning; either objective
   form delivers it.
3. **On one-exit trees in setting B three of the four runs agree (69.8%, 69.8%, 71.9%; start 44.3%) and one is lower:** `div`
   seed 1 at 50.5%. That run enters the door it announced only 72% of the time (91–100% in the others) and covers 2.29 distinct
   first doors per team (2.69–2.92 in the others). The same habit shows on the training trees (71%), where it costs nothing
   because every door leads to an exit.
4. **In setting A (6 of 9 dead ends are exits), changing `poly`'s count changed nothing measurable**, and `poly` holds the start's
   one-exit success better than `div` does. At allowance 4,000: `poly` with the exit count 96.4% and 97.4%, `poly` with the
   dead-end count 96.9%, `div` 86.5% and 93.8%, SFT start 97.9%. At allowance 2,500 the order is not stable across seeds
   (`poly` 72.9%, 69.3%; `div` 63.5%, 75.5%; start 68.8%).
5. **What still separates the two in setting A is acting on a teammate's report.** An explorer inside a branch that reads a
   report saying the branch is exhausted turns back in 74% and 58% of cases under `div` (seeds 1, 2), against 85% and 96% under
   `poly` and 97% for the start. The reports themselves are also worse under `div`: 7% and 9% of them name a branch that
   contains the exit, against 1% and 0% under `poly` and 0% for the start. One difference in form that could produce this:
   `poly`'s mean-success term pays for every explorer that finishes, `div` pays once any explorer does. I have not tested that
   explanation.
6. **Neither objective improves on the SFT start in setting A.** The start already spreads over 2.8 first doors and enters the
   exit's first door in 94% of attempts; the diversity objectives keep that (2.84–2.92, 95–97%) where normal MARL lost it
   (1.90, 55%).

## Caveats

- **Two seeds.** The seed-to-seed spread of `div` (50.5 vs 71.9 on one-exit trees in B; 86.5 vs 93.8 in A) is as large as any
  difference between the objectives. Read point 5 as a difference seen in both seeds, not as an established effect.
- **Report metrics match the demonstration wording.** If a policy's reports drift from the template under RL they are
  undercounted, which would also move the turn-back rate in point 5. The share of messages matching the templates is 98–100% in
  the setting-B runs, 96–100% for `poly` in setting A and 87–94% for `div` in setting A.
- **Setting-B start checkpoint was rebuilt.** The morning's `sft_B` was not kept, so it was retrained with the same recipe and
  all four setting-B runs here start from the rebuilt one. It matches the morning's on most cells (45.8 vs 46.4 with no easy
  exit) but is lower on one-exit trees (44.3 vs 51.0), so compare each run with its own start row.
- **`div` seed 1 in setting A is the morning run** (same start checkpoint; its count was already the exit count). `div` was not
  rerun in setting A with all nine exits because there the two counts are identical in every logged team.
- **Normal MARL was not rerun**; its score has no diversity term. Its rows are the morning's.
- **Short runs.** Setting B is compared at step 60 and setting A at step 50, as in the morning.
- **Checkpoints kept locally** in `sync_comm/results/s3_rl_models`: the rebuilt setting-B start and the final checkpoint of all
  seven runs.

![fig_fair_B_eval](figures/fig_fair_B_eval.png)

![fig_fair_B_curves](figures/fig_fair_B_curves.png)

![fig_fair_A6_eval](figures/fig_fair_A6_eval.png)

# Tables

## Setting B, one diversity count (distinct arithmetic families completed with an exit, of 3)

Training, first 5 → last 5 steps, per team of 4 (all exits open; all four runs start from the same rebuilt SFT checkpoint):

| Run | Steps | Explorers reaching an exit | Families completed per team | First door: addition | modular | multiplication | Messages sent | Tokens per team |
|---|---|---|---|---|---|---|---|---|
| Polychromic, family count, seed 1 | 60 | 3.60 → 3.96 | 1.63 → 2.81 | 0.33 → 0.34 | 0.33 → 0.33 | 0.34 → 0.33 | 13.02 → 9.44 | 6,204 → 4,660 |
| Polychromic, family count, seed 2 | 60 | 3.55 → 3.95 | 1.47 → 2.53 | 0.34 → 0.34 | 0.34 → 0.34 | 0.32 → 0.32 | 12.65 → 9.08 | 6,258 → 4,976 |
| Diverse, family count, seed 1 | 60 | 3.64 → 3.90 | 1.59 → 2.35 | 0.33 → 0.31 | 0.36 → 0.35 | 0.31 → 0.35 | 12.17 → 8.27 | 6,086 → 5,297 |
| Diverse, family count, seed 2 | 60 | 3.50 → 3.97 | 1.49 → 2.72 | 0.34 → 0.33 | 0.33 → 0.34 | 0.33 → 0.34 | 12.75 → 9.72 | 6,369 → 4,982 |

Held-out evaluation (32 trees x 6 seeds = 192 team attempts per cell, temperature 0.7, allowance 3,000, step-60 checkpoints). Team success (%), mean ± standard error over the six seed means:

| Policy | All exits open (training distribution) | No exit behind the easy family | One exit | Explorers that move | First door: addition / modular / multiplication (%) |
|---|---|---|---|---|---|
| SFT start (rebuilt), no RL | 100.0 ± 0.0 | 45.8 ± 2.4 | 44.3 ± 1.9 | 4.00 | 36 / 31 / 33 |
| Polychromic, family count, seed 1 | 100.0 ± 0.0 | 100.0 ± 0.0 | 69.8 ± 3.2 | 3.99 | 34 / 34 / 33 |
| Polychromic, family count, seed 2 | 100.0 ± 0.0 | 99.5 ± 0.5 | 69.8 ± 1.9 | 4.00 | 31 / 35 / 34 |
| Diverse, family count, seed 1 | 100.0 ± 0.0 | 98.4 ± 0.7 | 50.5 ± 1.7 | 4.00 | 34 / 31 / 35 |
| Diverse, family count, seed 2 | 100.0 ± 0.0 | 100.0 ± 0.0 | 71.9 ± 1.6 | 4.00 | 35 / 33 / 32 |
| Morning: SFT start | 100.0 ± 0.0 | 46.4 ± 2.2 | 51.0 ± 1.0 | 4.00 | 34 / 33 / 33 |
| Morning: normal MARL | 86.5 ± 1.9 | 70.3 ± 3.5 | 14.6 ± 1.9 | 4.00 | 38 / 32 / 30 |
| Morning: polychromic, dead-end count | 100.0 ± 0.0 | 45.8 ± 2.2 | 41.1 ± 1.9 | 4.00 | 36 / 29 / 35 |
| Morning: diverse, family count | 100.0 ± 0.0 | 99.5 ± 0.5 | 69.8 ± 3.5 | 4.00 | 33 / 35 / 32 |

The morning rows started from a different SFT run (same recipe; that checkpoint was not kept), so compare them with their own SFT-start row.

Mean of the two seeds, team success (%):

| Objective | All exits open (training distribution) | No exit behind the easy family | One exit |
|---|---|---|---|
| Polychromic, family count | 100.0 | 99.7 | 69.8 |
| Diverse, family count | 100.0 | 99.2 | 61.2 |

Competence, with all three branches forced to one family and every explorer running to its own end (32 trees x 6 seeds x 4 explorers): share of explorers that get through / share of answers that are right.

| Policy | Addition (easy) | Modular arithmetic (medium) | Multiplication (hard) |
|---|---|---|---|
| SFT start (rebuilt), no RL | 1.00 / 0.95 | 0.56 / 0.23 | 0.28 / 0.14 |
| Polychromic, family count, seed 1 | 1.00 / 0.93 | 0.99 / 0.86 | 0.99 / 0.78 |
| Polychromic, family count, seed 2 | 1.00 / 0.88 | 0.97 / 0.56 | 0.96 / 0.61 |
| Diverse, family count, seed 1 | 0.99 / 0.84 | 0.97 / 0.68 | 0.99 / 0.75 |
| Diverse, family count, seed 2 | 0.99 / 0.72 | 0.98 / 0.72 | 0.99 / 0.83 |
| Morning: SFT start | 1.00 / 0.95 | 0.57 / 0.23 | 0.26 / 0.13 |
| Morning: normal MARL | 0.51 / 0.66 | 0.05 / 0.13 | 0.65 / 0.86 |
| Morning: polychromic, dead-end count | 1.00 / 0.90 | 0.73 / 0.31 | 0.19 / 0.11 |
| Morning: diverse, family count | 1.00 / 0.93 | 0.99 / 0.80 | 0.96 / 0.59 |

Paired differences in team success over the six evaluation seeds (uncorrected two-sided t test; these compare single training runs):

| Comparison | Difference (points) | p |
|---|---|---|
| Diverse vs polychromic, seed 1: All exits open (training distribution) | +0.0 | nan |
| Diverse vs polychromic, seed 2: All exits open (training distribution) | +0.0 | nan |
| Polychromic seed 1 vs SFT start: All exits open (training distribution) | +0.0 | nan |
| Polychromic seed 2 vs SFT start: All exits open (training distribution) | +0.0 | nan |
| Diverse seed 1 vs SFT start: All exits open (training distribution) | +0.0 | nan |
| Diverse seed 2 vs SFT start: All exits open (training distribution) | +0.0 | nan |
| Diverse vs polychromic, seed 1: No exit behind the easy family | -1.6 | 0.0756 |
| Diverse vs polychromic, seed 2: No exit behind the easy family | +0.5 | 0.3632 |
| Polychromic seed 1 vs SFT start: No exit behind the easy family | +54.2 | 0.0000 |
| Polychromic seed 2 vs SFT start: No exit behind the easy family | +53.6 | 0.0000 |
| Diverse seed 1 vs SFT start: No exit behind the easy family | +52.6 | 0.0000 |
| Diverse seed 2 vs SFT start: No exit behind the easy family | +54.2 | 0.0000 |
| Diverse vs polychromic, seed 1: One exit | -19.3 | 0.0052 |
| Diverse vs polychromic, seed 2: One exit | +2.1 | 0.1019 |
| Polychromic seed 1 vs SFT start: One exit | +25.5 | 0.0021 |
| Polychromic seed 2 vs SFT start: One exit | +25.5 | 0.0001 |
| Diverse seed 1 vs SFT start: One exit | +6.2 | 0.0006 |
| Diverse seed 2 vs SFT start: One exit | +27.6 | 0.0000 |

## Setting A with 6 of 9 dead ends exits, one diversity count (distinct exits reached, of 4)

Every run starts from the same team-SFT checkpoint as the morning runs. Training, first 5 → last 5 steps, per team of 4:

| Run | Steps | Explorers reaching an exit | Distinct exits reached | Dead ends stood in | Distinct first doors | Messages sent | Messages read (calls) | Tokens per team | Room overlap |
|---|---|---|---|---|---|---|---|---|---|
| Polychromic, exit count, seed 1 | 50 | 3.76 → 3.67 | 3.17 → 3.27 | 4.57 → 4.76 | 2.73 → 2.86 | 12.07 → 14.37 | 12.86 → 19.18 | 4,869 → 5,500 | 0.22 → 0.19 |
| Polychromic, exit count, seed 2 | 50 | 3.54 → 3.62 | 2.86 → 3.26 | 4.53 → 4.72 | 2.56 → 2.80 | 12.41 → 13.54 | 12.38 → 15.57 | 5,083 → 5,091 | 0.26 → 0.19 |
| Diverse, exit count, seed 1 (morning) | 50 | 3.73 → 3.64 | 3.19 → 3.48 | 4.62 → 4.92 | 2.81 → 2.89 | 12.54 → 14.14 | 14.36 → 16.96 | 4,930 → 5,123 | 0.20 → 0.15 |
| Diverse, exit count, seed 2 | 50 | 3.50 → 3.07 | 2.99 → 2.85 | 4.75 → 4.20 | 2.77 → 2.55 | 13.07 → 12.69 | 13.68 → 16.01 | 5,179 → 5,024 | 0.21 → 0.14 |
| Polychromic, dead-end count, seed 1 (morning) | 50 | 3.71 → 3.70 | 3.15 → 3.49 | 4.69 → 5.06 | 2.80 → 2.79 | 12.91 → 13.42 | 14.53 → 16.53 | 5,051 → 5,156 | 0.21 → 0.17 |
| Normal MARL, seed 1 (morning) | 50 | 3.78 → 3.96 | 3.02 → 2.57 | 4.42 → 3.66 | 2.47 → 1.97 | 11.86 → 1.53 | 11.80 → 1.11 | 4,859 → 3,696 | 0.27 → 0.40 |

Held-out evaluation with one exit (32 trees x 6 seeds = 192 team attempts per cell, temperature 0.7, step-50 checkpoints). Team success (%), mean ± standard error over the six seed means:

| Policy | Allowance 2,500 | Allowance 4,000 | Training distribution (6 exits, 2,500) | Explorers that move | Distinct first doors | Exit's first door entered (%) | Messages per team | Room overlap |
|---|---|---|---|---|---|---|---|---|
| SFT start, no RL | 68.8 ± 4.8 | 97.9 ± 1.3 | n/a | 4.00 | 2.81 | 94 | 16.9 | 0.207 |
| Polychromic, exit count, seed 1 | 72.9 ± 2.8 | 96.4 ± 1.0 | 100.0 ± 0.0 | 4.00 | 2.92 | 96 | 20.3 | 0.177 |
| Polychromic, exit count, seed 2 | 69.3 ± 3.7 | 97.4 ± 0.5 | 100.0 ± 0.0 | 4.00 | 2.86 | 96 | 16.9 | 0.199 |
| Diverse, exit count, seed 1 (morning) | 63.5 ± 2.1 | 86.5 ± 2.1 | 100.0 ± 0.0 | 4.00 | 2.86 | 95 | 23.0 | 0.168 |
| Diverse, exit count, seed 2 | 75.5 ± 2.6 | 93.8 ± 2.6 | 100.0 ± 0.0 | 3.93 | 2.90 | 97 | 19.5 | 0.163 |
| Polychromic, dead-end count, seed 1 (morning) | 69.3 ± 4.1 | 96.9 ± 1.6 | 100.0 ± 0.0 | 4.00 | 2.65 | 89 | 15.9 | 0.216 |
| Normal MARL, seed 1 (morning) | 53.1 ± 1.4 | 84.4 ± 1.1 | 99.5 ± 0.5 | 4.00 | 1.90 | 55 | 7.4 | 0.445 |

Mean of the two seeds, team success with one exit (%):

| Objective | Allowance 2,500 | Allowance 4,000 |
|---|---|---|
| Polychromic, exit count | 71.1 | 96.9 |
| Diverse, exit count | 69.5 | 90.1 |

Paired differences in team success over the six evaluation seeds (uncorrected two-sided t test; these compare single training runs):

| Comparison | Difference (points) | p |
|---|---|---|
| Polychromic (exit count) vs diverse, seed 1, allowance 4,000 | +9.9 | 0.0083 |
| Polychromic (exit count) vs diverse, seed 2, allowance 4,000 | +3.6 | 0.2722 |
| Polychromic, exit count vs dead-end count, seed 1, allowance 4,000 | -0.5 | 0.7711 |
| Polychromic (exit count) seed 1 vs SFT start, allowance 4,000 | -1.6 | 0.4150 |
| Polychromic (exit count) seed 2 vs SFT start, allowance 4,000 | -0.5 | 0.7711 |
| Diverse seed 2 vs SFT start, allowance 4,000 | -4.2 | 0.1747 |
| Polychromic (exit count) vs diverse, seed 1, allowance 2,500 | +9.4 | 0.0301 |
| Polychromic (exit count) vs diverse, seed 2, allowance 2,500 | -6.2 | 0.1820 |
| Polychromic, exit count vs dead-end count, seed 1, allowance 2,500 | +3.6 | 0.3284 |
| Polychromic (exit count) seed 1 vs SFT start, allowance 2,500 | +4.2 | 0.3791 |
| Polychromic (exit count) seed 2 vs SFT start, allowance 2,500 | +0.5 | 0.9488 |
| Diverse seed 2 vs SFT start, allowance 2,500 | +6.8 | 0.3868 |
