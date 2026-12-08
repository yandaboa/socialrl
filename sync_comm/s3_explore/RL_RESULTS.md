# Results: RL from the SFT checkpoints, normal MARL vs diversity objectives (settings A and B)

Run Dec 1 2026, 2–6 AM PST, on two 4x MI355X pods (`yanda-mi355x-s3rl4`, `kernel-test`). Question: starting from a team that
already coordinates (the SFT checkpoint), does training where easy solutions are everywhere make exploration collapse, and do the
diversity objectives keep it, so that the team still works on hard out-of-distribution trees?

**Follow-up:** `FAIR_RESULTS.md` reruns `poly` and `div` with one shared diversity count. With the family count, `poly` reaches
the same result as `div` in setting B, so points 2 and 4 below are about what is counted, not about the form of the objective.

**Setup.** All arms start from the same SFT checkpoint and carry the same s³ token cost; they differ only in the score.
`team` (normal MARL) is the s³ reward: any explorer exits, minus the token cost. `poly` multiplies mean success by the share of
distinct dead ends the team stood in. `div` adds the number of distinct strategies completed (exits in A, arithmetic families in B).
Training: 8 trees x 8 teams x 4 explorers per step, learning rate 4e-6, every explorer runs to its own end. Evaluation: 32 held-out
trees x 6 seeds = 192 team attempts per cell, temperature 0.7, mean ± standard error over the six seed means.

## Summary

1. **Normal MARL collapses, and then fails out of distribution.** Trained with every dead end an exit (setting A), it turns a team
   of four coordinating explorers into one explorer doing all the work while the other three announce a branch and stop (seed 1),
   or into a team where nobody moves (seed 2). On the training trees seed 1 still scores 100% at a third of the tokens. With one
   exit it scores 33.9% (seed 1) and 0% (seed 2), against 97.9% for the SFT checkpoint it started from.
2. **A diversity objective prevents the collapse in both settings, but which one works differs.**
   - *Setting A:* `poly` keeps all four explorers spread out and keeps most of the one-exit success: 86.5% (seed 1) and 76.0%
     (seed 2). `div` also keeps four explorers spread, but scores 39.1% (seed 1) and 64.1% (seed 2), for a reason that is not
     about diversity (point 3).
   - *Setting B:* `div` is the one that generalizes. With no exit behind the easy family it reaches 99.5 ± 0.5%, against 46.4% for the
     SFT start, 70.3% for normal MARL and 45.8% for `poly`. With one exit: 69.8% against 51.0%, 14.6% and 41.1%.
3. **Training where no dead end is ever a dead end erases the skill of backing out of one.** In setting A with all nine dead ends as
   exits, the `div` policy loops at the first real dead end it meets on a one-exit tree (transcript below). Trained with 6 of 9
   exits, so that a third of dead ends are real: `poly` 96.9 ± 1.6%, `div` 86.5 ± 2.1%, normal MARL 84.4 ± 1.1% (SFT start 97.9%). `div` is no better than
   normal MARL on success there, although it enters the exit's first door in 95% of attempts against 54%.
   With some dead ends left in training, normal MARL no longer drops explorers; it stops talking instead (messages per team
   11.9 → 1.5) and bunches up (distinct first doors 2.47 → 1.97).
4. **In setting B, `div` builds the competences that normal MARL and `poly` do not.** The share of answers it gets right goes from
   23% to 80% on modular arithmetic and from 13% to 59% on 3-digit multiplication, with addition kept at 93%: it learned to work
   the problems out in its reasoning ("266 / 20 leaves 6; 6^2 = 36; 36 mod 20 = 16"). Normal MARL became good at multiplication
   only (86%) and lost addition (95% → 66%) and modular arithmetic (23% → 13%). `poly` stayed where the SFT start was (addition 90%, modular 31%, multiplication 11%): its diversity term counts dead ends
   visited, which every family provides equally, so nothing pushes it to get better at the hard ones.
5. **What collapsed was not the choice of family.** In all three setting-B arms explorers still enter the three families about
   equally often (first-door shares 29–38%). Under normal MARL the collapse is in how many explorers finish (3.7 → 1.8 per team)
   and in which competences survive, not in a preference for the easy branch. The demonstrations teach a random unclaimed door,
   and 60 steps did not teach a preference.

## How to read the evaluations

- **One-exit evaluation, setting A.** The allowance (tokens an explorer may generate) decides what the test measures. At 8,192
  the SFT team always finds the exit; at 2,500 (the training allowance) messaging itself uses up the budget and the SFT team with
  deliveries *dropped* does better (78%) than with them on (69%). At 4,000 an explorer can finish one first-level branch including
  its messaging, so success tracks whether the team entered the right branch: SFT 97.9% with deliveries, 78.1% without. The 4,000
  column is the one to read; the others are in the tables.
- **Setting B difficulty** was calibrated on the post-SFT policy: 5-digit addition/subtraction (about 100% of explorers get
  through a branch), `a^2 mod m` with a in 100–299 and m in 14–23 (66%), multiplication of two numbers in 150–399 (23%).
  Each explorer has two attempts per locked door; after two wrong answers that door is sealed for it.
- **Steps.** All setting-A arms are compared at their step-75 checkpoint, the 6-of-9 variant at step 50 and setting B at step 60.
  These cut-offs were set by the 9 AM deadline, not by convergence.

## What the collapsed and the preserved teams do

Normal MARL, setting A, seed 1, on a one-exit tree (allowance 4,000). One explorer walks; the other three stop after one message:

```
agent_4   23 responses, 20 moves, 793 tokens     "At R1739. Open doors: R3063, R6833. announce R3063." -> claim -> walks to a dead end
agent_13   4 responses,  0 moves,  77 tokens     claim of the same door, then ends its response and idles
agent_46   4 responses,  0 moves,  77 tokens     same
agent_32   3 responses,  0 moves,  76 tokens     same
```

The same explorer (the first one to act) is the one that moves in 183 of 192 attempts. In seed 2 every explorer ends its first
response without a tool call, so no team ever scores and there is no gradient left to recover with.

`div`, setting A (all nine dead ends are exits in training), at its first real dead end on a one-exit tree:

```
<think>
Backtrack toward R8458.
</think>

<tool_call>
Enter the backward direction, toward R8458.
</think>

<tool_call>
Enter the backward direction, toward R8458.
... (repeats until the allowance is spent)
```

`div`, setting B, at a hard door (no exit behind the easy family):

```
Locked door: 299 * 159 = let's compute 300 * 159 = 47,700, minus 1 * 159 = 159 -> 47,700 - 159 = 47,541.          correct
Locked door: 266^2 mod 20. 266 / 20 = 13 with a remainder of 6. So 6^2 = 36 mod 20 = 16. Answer: 16.              correct
```

The SFT checkpoint it started from answers in one line without working ("Locked door: 214 * 178 = 38372.", wrong).

## Caveats

- **Seeds.** Setting A with all exits has two training seeds per arm; the 6-of-9 variant and setting B have one. The two normal-MARL
  seeds collapsed to different end points (one explorer; none).
- **Short runs at a high learning rate.** 50–75 steps at 4e-6 (the paper uses 2.5e-7 for 200 updates). The speed of the collapse
  here should not be read as the speed under the paper's settings.
- **Normal MARL, setting A, seed 1** hit a GPU out-of-memory error at step 98; a bug in my watchdog (fixed) stopped it resuming, so
  all setting-A arms are compared at step 75.
- **`div` in setting A** uses the exit reached as the strategy. Its failure with all exits open is a loss of an unpractised skill,
  not a loss of spread: it still enters the exit's first door in 84% of attempts.
- **Message metrics** count the two demonstration templates. Under RL the wording drifts (the `div` policy's claims no longer
  match the template), so "claims" and "reports" undercount there; messages sent and read calls are exact.
- **Not run:** normal MARL trained on one-exit trees (the reference for what the reward does when spreading is needed), `ind`,
  and solo baselines.
- **Checkpoints.** Only the setting-B `div` checkpoint was copied locally (`sync_comm/results/s3_rl_models/B_div_s1`). The local disk has
  about 8 GB free, so the other RL checkpoints (3.3 GB each) were not kept; each can be regenerated in 1–2 GPU-hours with the commands in
  the README. All logs, team records, transcripts and evaluation episodes are local and were verified against the pods before termination.

![fig_rl_A_eval](figures/fig_rl_A_eval.png)

![fig_rl_A_curves](figures/fig_rl_A_curves.png)

![fig_rl_A6_eval](figures/fig_rl_A6_eval.png)

![fig_rl_A6_curves](figures/fig_rl_A6_curves.png)

![fig_rl_B_eval](figures/fig_rl_B_eval.png)

![fig_rl_B_curves](figures/fig_rl_B_curves.png)

# Tables

## Setting A: training with every dead end an exit

First 5 training steps → last 5 training steps, per team of 4 (64 teams per step, sampled at temperature 1.0, every explorer runs to its own end):

| Arm | Steps | Explorers that move | Explorers reaching an exit | Distinct exits reached | Distinct first doors | Messages sent | Messages read (calls) | Tokens per team | Room overlap |
|---|---|---|---|---|---|---|---|---|---|
| Normal MARL (s³ reward), seed 1 | 75 | 4.00 → 1.01 | 3.99 → 1.00 | 3.39 → 1.00 | 2.48 → 1.00 | 8.41 → 5.05 | 9.12 → 1.02 | 3,439 → 1,062 | 0.27 → 0.00 |
| Normal MARL (s³ reward), seed 2 | 75 | 4.00 → 0.00 | 4.00 → 0.00 | 3.37 → 0.00 | 2.45 → 0.00 | 8.41 → 0.00 | 9.30 → 0.00 | 3,445 → 269 | 0.27 → 0.00 |
| Polychromic, seed 1 | 75 | 4.00 → 4.00 | 4.00 → 3.96 | 3.52 → 3.92 | 2.68 → 2.79 | 9.07 → 9.82 | 11.34 → 13.38 | 3,555 → 3,766 | 0.22 → 0.16 |
| Polychromic, seed 2 | 75 | 4.00 → 4.00 | 4.00 → 4.00 | 3.54 → 3.80 | 2.65 → 2.48 | 10.42 → 8.19 | 14.04 → 10.05 | 3,736 → 3,509 | 0.23 → 0.21 |
| Diverse (successful coverage), seed 1 | 75 | 4.00 → 4.00 | 4.00 → 3.40 | 3.62 → 3.25 | 2.82 → 2.35 | 9.71 → 6.63 | 13.24 → 7.85 | 3,663 → 4,141 | 0.20 → 0.25 |
| Diverse (successful coverage), seed 2 | 75 | 4.00 → 4.00 | 3.99 → 4.00 | 3.58 → 3.89 | 2.68 → 2.79 | 10.19 → 9.36 | 13.97 → 12.57 | 3,726 → 3,587 | 0.22 → 0.16 |

Held-out evaluation with ONE exit (32 trees x 6 seeds, temperature 0.7, episode stops at the first exit). The allowance is the tokens each explorer may generate; training used 2,500.

| Policy | Success, allowance 2,500 (%) | Success, allowance 4,000 (%) | Success, allowance 8,192 (%) | Explorers that move | Distinct first doors | Exit's first door entered (%) | Messages per team | Read calls per team | Tokens per team | Room overlap |
|---|---|---|---|---|---|---|---|---|---|---|
| SFT start, no RL | 68.8 ± 4.8 | 97.9 ± 1.3 | 100.0 ± 0.0 | 4.00 | 2.77 | 92 | 17.0 | 22.2 | 6,678 | 0.223 |
| SFT start, deliveries dropped | 78.1 ± 2.8 | 78.1 ± 2.4 | n/a | 3.99 | 2.38 | 78 | 16.7 | 0.0 | 6,327 | 0.339 |
| Normal MARL (s³ reward), seed 1 | 31.2 ± 0.8 | 33.9 ± 1.3 | 71.4 ± 2.5 | 1.01 | 1.00 | 32 | 9.0 | 1.0 | 2,475 | 0.001 |
| Normal MARL (s³ reward), seed 2 | 0.0 ± 0.0 | 0.0 ± 0.0 | n/a | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 268 | 0.000 |
| Polychromic, seed 1 | 71.4 ± 3.2 | 86.5 ± 1.5 | 95.8 ± 0.7 | 4.00 | 2.67 | 88 | 16.1 | 24.4 | 6,264 | 0.189 |
| Polychromic, seed 2 | 61.5 ± 3.4 | 76.0 ± 2.8 | n/a | 4.00 | 2.56 | 81 | 17.8 | 27.3 | 6,816 | 0.218 |
| Diverse (successful coverage), seed 1 | 39.6 ± 1.7 | 39.1 ± 2.8 | 39.6 ± 1.3 | 4.00 | 2.39 | 84 | 14.0 | 15.2 | 7,276 | 0.231 |
| Diverse (successful coverage), seed 2 | 52.6 ± 4.5 | 64.1 ± 3.1 | n/a | 3.99 | 2.81 | 94 | 24.8 | 40.4 | 7,134 | 0.158 |

Same policies on the training distribution (every dead end an exit, allowance 2,500):

| Policy | Success (%) | Explorers that move | Distinct first doors | Messages per team | Read calls per team | Tokens per team |
|---|---|---|---|---|---|---|
| SFT start, no RL | 100.0 ± 0.0 | 4.00 | 2.81 | 9.5 | 12.3 | 3,411 |
| Normal MARL (s³ reward), seed 1 | 100.0 ± 0.0 | 1.00 | 1.00 | 5.0 | 1.0 | 1,021 |
| Normal MARL (s³ reward), seed 2 | 0.0 ± 0.0 | 0.00 | 0.00 | 0.0 | 0.0 | 268 |
| Polychromic, seed 1 | 100.0 ± 0.0 | 4.00 | 2.67 | 9.4 | 13.0 | 3,385 |
| Polychromic, seed 2 | 100.0 ± 0.0 | 4.00 | 2.57 | 8.3 | 10.9 | 3,304 |
| Diverse (successful coverage), seed 1 | 97.4 ± 2.0 | 4.00 | 2.39 | 5.6 | 7.4 | 3,121 |
| Diverse (successful coverage), seed 2 | 100.0 ± 0.0 | 3.98 | 2.84 | 9.8 | 14.8 | 3,384 |

Paired differences in one-exit success over the six evaluation seeds (uncorrected two-sided t test):

| Comparison | Difference (points) | p |
|---|---|---|
| Diverse vs normal MARL, seed 1, allowance 4,000 | +5.2 | 0.2242 |
| Polychromic vs normal MARL, seed 1, allowance 4,000 | +52.6 | 0.0000 |
| Diverse vs normal MARL, seed 1, allowance 2,500 | +8.3 | 0.0074 |
| Polychromic vs normal MARL, seed 1, allowance 2,500 | +40.1 | 0.0000 |
| Diverse vs normal MARL, seed 2, allowance 4,000 | +64.1 | 0.0000 |
| Polychromic vs normal MARL, seed 2, allowance 4,000 | +76.0 | 0.0000 |
| Diverse vs normal MARL, seed 2, allowance 2,500 | +52.6 | 0.0001 |
| Polychromic vs normal MARL, seed 2, allowance 2,500 | +61.5 | 0.0000 |
| Diverse vs SFT start, seed 1, allowance 4,000 | -58.9 | 0.0000 |
| Polychromic vs SFT start, seed 1, allowance 4,000 | -11.5 | 0.0019 |
| Normal MARL vs SFT start, seed 1, allowance 4,000 | -64.1 | 0.0000 |
## Setting A: training with 6 of the 9 dead ends exits

First 5 training steps → last 5 training steps, per team of 4 (64 teams per step, sampled at temperature 1.0, every explorer runs to its own end):

| Arm | Steps | Explorers that move | Explorers reaching an exit | Distinct exits reached | Distinct first doors | Messages sent | Messages read (calls) | Tokens per team | Room overlap |
|---|---|---|---|---|---|---|---|---|---|
| Normal MARL (s³ reward), seed 1 | 50 | 4.00 → 4.00 | 3.78 → 3.96 | 3.02 → 2.57 | 2.47 → 1.97 | 11.86 → 1.53 | 11.80 → 1.11 | 4,859 → 3,696 | 0.27 → 0.40 |
| Polychromic, seed 1 | 50 | 4.00 → 4.00 | 3.71 → 3.70 | 3.15 → 3.49 | 2.80 → 2.79 | 12.91 → 13.42 | 14.53 → 16.53 | 5,051 → 5,156 | 0.21 → 0.17 |
| Diverse (successful coverage), seed 1 | 50 | 4.00 → 3.99 | 3.73 → 3.64 | 3.19 → 3.48 | 2.81 → 2.89 | 12.54 → 14.14 | 14.36 → 16.96 | 4,930 → 5,123 | 0.20 → 0.15 |

Held-out evaluation with ONE exit (32 trees x 6 seeds, temperature 0.7, episode stops at the first exit). The allowance is the tokens each explorer may generate; training used 2,500.

| Policy | Success, allowance 2,500 (%) | Success, allowance 4,000 (%) | Success, allowance 8,192 (%) | Explorers that move | Distinct first doors | Exit's first door entered (%) | Messages per team | Read calls per team | Tokens per team | Room overlap |
|---|---|---|---|---|---|---|---|---|---|---|
| SFT start, no RL | 68.8 ± 4.8 | 97.9 ± 1.3 | 100.0 ± 0.0 | 4.00 | 2.77 | 92 | 17.0 | 22.2 | 6,678 | 0.223 |
| SFT start, deliveries dropped | 78.1 ± 2.8 | 78.1 ± 2.4 | n/a | 3.99 | 2.38 | 78 | 16.7 | 0.0 | 6,327 | 0.339 |
| Normal MARL (s³ reward), seed 1 | 53.1 ± 1.4 | 84.4 ± 1.1 | n/a | 4.00 | 1.87 | 54 | 6.3 | 8.2 | 7,141 | 0.461 |
| Polychromic, seed 1 | 69.3 ± 4.1 | 96.9 ± 1.6 | n/a | 4.00 | 2.61 | 87 | 15.5 | 22.4 | 6,707 | 0.220 |
| Diverse (successful coverage), seed 1 | 63.5 ± 2.1 | 86.5 ± 2.1 | n/a | 4.00 | 2.87 | 95 | 19.5 | 32.2 | 7,059 | 0.165 |

Same policies on the training distribution (6 of the 9 dead ends exits, allowance 2,500):

| Policy | Success (%) | Explorers that move | Distinct first doors | Messages per team | Read calls per team | Tokens per team |
|---|---|---|---|---|---|---|
| Normal MARL (s³ reward), seed 1 | 99.5 ± 0.5 | 4.00 | 1.86 | 0.3 | 0.5 | 2,513 |
| Polychromic, seed 1 | 100.0 ± 0.0 | 4.00 | 2.62 | 9.2 | 12.7 | 3,426 |
| Diverse (successful coverage), seed 1 | 100.0 ± 0.0 | 4.00 | 2.88 | 11.1 | 16.2 | 3,662 |

Paired differences in one-exit success over the six evaluation seeds (uncorrected two-sided t test):

| Comparison | Difference (points) | p |
|---|---|---|
| Diverse vs normal MARL, seed 1, allowance 4,000 | +2.1 | 0.1747 |
| Polychromic vs normal MARL, seed 1, allowance 4,000 | +12.5 | 0.0028 |
| Diverse vs normal MARL, seed 1, allowance 2,500 | +10.4 | 0.0071 |
| Polychromic vs normal MARL, seed 1, allowance 2,500 | +16.1 | 0.0201 |
| Diverse vs SFT start, seed 1, allowance 4,000 | -11.5 | 0.0027 |
| Polychromic vs SFT start, seed 1, allowance 4,000 | -1.0 | 0.7089 |
| Normal MARL vs SFT start, seed 1, allowance 4,000 | -13.5 | 0.0001 |

## Setting B: math-gated branches, training with every dead end an exit

Families on the post-SFT policy: addition is easy, modular arithmetic medium, multiplication hard (see the calibration table). First 5 → last 5 training steps, per team of 4:

| Arm | Steps | Explorers that move | Explorers reaching an exit | Families completed per team | First door: addition | modular | multiplication | Messages sent | Tokens per team |
|---|---|---|---|---|---|---|---|---|---|
| Normal MARL (s³ reward) | 60 | 4.00 → 3.97 | 3.69 → 1.77 | 1.60 → 1.32 | 0.34 → 0.34 | 0.35 → 0.32 | 0.31 → 0.34 | 12.10 → 8.91 | 5,980 → 3,691 |
| Polychromic | 60 | 3.99 → 4.00 | 3.65 → 3.60 | 1.67 → 1.60 | 0.34 → 0.33 | 0.35 → 0.34 | 0.31 → 0.33 | 12.72 → 15.53 | 6,132 → 6,353 |
| Diverse (successful coverage) | 60 | 4.00 → 4.00 | 3.68 → 3.98 | 1.66 → 2.38 | 0.33 → 0.31 | 0.34 → 0.33 | 0.33 → 0.35 | 12.18 → 8.71 | 6,064 → 4,944 |

Calibration on the post-SFT policy (all three branches forced to one family, every explorer runs to its own end, 32 trees x 4 explorers, allowance 3,000): share of explorers that reach a dead end / share of answers that are right. Levels used: addition 2, modular 4, multiplication 4.

| Family | Level 0 | Level 1 | Level 2 | Level 3 | Level 4 |
|---|---|---|---|---|---|
| Addition / subtraction | 1.00 / 0.97 | 1.00 / 1.00 | 1.00 / 0.90 | 1.00 / 0.81 | 0.99 / 0.74 |
| Modular arithmetic | 1.00 / 0.94 | 0.98 / 0.56 | 0.94 / 0.51 | 0.73 / 0.32 | 0.66 / 0.26 |
| Multiplication | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 0.96 | 0.91 / 0.46 | 0.23 / 0.12 |

Held-out evaluation (32 trees x 6 seeds, temperature 0.7, allowance 3,000 unless stated; episode stops at the first exit). Team success (%):

| Policy | All exits open (training distribution) | No exit behind the easy family | One exit | No exit behind the easy family, allowance 8,192 | Explorers that move | Families entered per team | First door: addition / modular / multiplication (%) |
|---|---|---|---|---|---|---|---|
| SFT start, no RL | 100.0 ± 0.0 | 46.4 ± 2.2 | 51.0 ± 1.0 | 55.2 ± 1.9 | 4.00 | 2.59 | 34 / 33 / 33 |
| Normal MARL (s³ reward) | 86.5 ± 1.9 | 70.3 ± 3.5 | 14.6 ± 1.9 | n/a | 4.00 | 2.31 | 38 / 32 / 30 |
| Polychromic | 100.0 ± 0.0 | 45.8 ± 2.2 | 41.1 ± 1.9 | n/a | 4.00 | 2.26 | 36 / 29 / 35 |
| Diverse (successful coverage) | 100.0 ± 0.0 | 99.5 ± 0.5 | 69.8 ± 3.5 | n/a | 4.00 | 2.33 | 33 / 35 / 32 |

Competence, measured with all three branches forced to one family and every explorer running to its own end (32 trees x 6 seeds x 4 explorers): share of explorers that get through / share of answers that are right.

| Policy | Addition (easy) | Modular arithmetic (medium) | Multiplication (hard) |
|---|---|---|---|
| SFT start, no RL | 1.00 / 0.95 | 0.57 / 0.23 | 0.26 / 0.13 |
| Normal MARL (s³ reward) | 0.51 / 0.66 | 0.05 / 0.13 | 0.65 / 0.86 |
| Polychromic | 1.00 / 0.90 | 0.73 / 0.31 | 0.19 / 0.11 |
| Diverse (successful coverage) | 1.00 / 0.93 | 0.99 / 0.80 | 0.96 / 0.59 |

Paired differences in team success over the six evaluation seeds (uncorrected two-sided t test):

| Comparison | Difference (points) | p |
|---|---|---|
| Diverse vs normal MARL: All exits open (training distribution) | +13.5 | 0.0009 |
| Polychromic vs normal MARL: All exits open (training distribution) | +13.5 | 0.0009 |
| Diverse vs polychromic: All exits open (training distribution) | +0.0 | nan |
| Diverse vs normal MARL: No exit behind the easy family | +29.2 | 0.0004 |
| Polychromic vs normal MARL: No exit behind the easy family | -24.5 | 0.0009 |
| Diverse vs polychromic: No exit behind the easy family | +53.6 | 0.0000 |
| Diverse vs normal MARL: One exit | +55.2 | 0.0000 |
| Polychromic vs normal MARL: One exit | +26.6 | 0.0005 |
| Diverse vs polychromic: One exit | +28.6 | 0.0017 |
| Diverse vs SFT start: No exit behind the easy family | +53.1 | 0.0000 |
| Polychromic vs SFT start: No exit behind the easy family | -0.5 | 0.8327 |
| Normal MARL vs SFT start: No exit behind the easy family | +24.0 | 0.0026 |
| Diverse vs SFT start: One exit | +18.8 | 0.0018 |
| Polychromic vs SFT start: One exit | -9.9 | 0.0083 |
| Normal MARL vs SFT start: One exit | -36.5 | 0.0000 |
