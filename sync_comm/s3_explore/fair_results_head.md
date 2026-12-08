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
