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
