# Results: average-reward MARL, the ablation of the diversity term

Run Dec 2 2026, 4:27–7:45 AM PST, on one 6x MI355X pod (`yanda-mi355x-6b`). Normal MARL (the s³ reward) and the diversity
objectives differ in two ways at once: the diversity objectives pay for every explorer that exits, and they pay for distinct
strategies. The objective added here separates the two:

- `team` (normal MARL) = 1 if any explorer exits
- `mean` (average-reward MARL) = share of explorers that exit
- `poly` = share of explorers that exit × share of distinct strategies completed
- `div` = ½ if any explorer exits + ½ × share of distinct strategies completed

All four are multiplied by the same s³ token cost. `team` vs `mean` isolates paying every explorer; `mean` vs `poly` isolates
the diversity factor. Settings, steps and evaluations are the same as in `RL_RESULTS.md` and `FAIR_RESULTS.md`.

## Out-of-distribution team success (%)

192 held-out attempts per training run; two or three numbers are separate training seeds.

| Trained on → tested on | SFT start | `team` | `mean` | `poly` | `div` |
|---|---|---|---|---|---|
| A, every dead end an exit → one exit | 97.9 | 33.9 / 0.0 | 38.0 / 54.2 | 86.5 / 76.0 | 39.1 / 64.1 |
| A, 6 of 9 dead ends exits → one exit | 97.9 | 84.4 | 59.9 | 96.4 / 97.4 | 86.5 / 93.8 |
| B, all exits open → no exit behind the easy family | 45.8 / 46.4 | 0.0 / 70.3 | 61.5 / 6.2 | 100.0 / 99.5 | 98.4 / 100.0 / 99.5 |
| B, all exits open → one exit | 44.3 / 51.0 | 0.0 / 14.6 | 28.6 / 33.9 | 69.8 / 69.8 | 50.5 / 71.9 / 69.8 |

Setting A is at allowance 4,000 and setting B at 3,000.

## Summary

1. **Paying every explorer fixes the collapse of participation, not the collapse of exploration.** Under `mean` all four explorers
   keep walking and exiting to the end of training (4.00 of 4 in setting A, 3.8 of 4 in setting B), where `team` ends with one
   explorer walking or none. But the team stops spreading: distinct first doors per team fall from 2.5 to 1.0–1.5 in setting A and
   to 1.0–1.3 in setting B.
2. **In setting A the `mean` team also stops messaging** (8.4 → 0.0 messages per team with every dead end an exit) and scores
   38.0 / 54.2 on one-exit trees. `poly`, which differs only by the diversity factor, scores 86.5 / 76.0.
3. **In setting B the `mean` team converges on one door.** In seed 2 every explorer enters the addition branch in every
   evaluation attempt, so with no exit behind addition it scores 6.2. In seed 1 the whole team enters one branch together
   (addition 31%, modular 47%, multiplication 22% of attempts) and scores 61.5. `poly` scores 100.0 / 99.5.
4. **`mean` learns multiplication but does not use it.** With every branch forced to one family, the share of `mean` explorers
   that get through is 0.98 / 0.99 for multiplication (start 0.28) and 0.76 / 0.71 for modular arithmetic (start 0.56;
   `poly` 0.99 / 0.97). So its out-of-distribution failures come mostly from where the team goes, all four through one door,
   and only partly from what it can solve.
5. **Normal MARL from the rebuilt setting-B start collapsed completely** (`B_team_r1`): from step 20 no explorer moves, and it
   scores 0 on every test, including the training distribution. The Dec 1 seed, from the earlier start, kept only
   multiplication (70.3 and 14.6). Two seeds, two different collapses, as in setting A.

So the diversity factor, not the averaging, is what carries the out-of-distribution result.

## Caveats

- **Two seeds** for `mean` in setting A with every dead end an exit and in setting B; one in the 6-of-9 variant. The two
  setting-B seeds differ a lot on the blocked test (61.5 vs 6.2) because they converged on different doors.
- **Starts.** The `mean` runs and `B_team_r1` start from the same checkpoints as the runs they are compared with (`sft_A`; the
  rebuilt `sft_B`, md5-verified on upload).
- **Short runs**, as before: setting A at step 75 (50 in the 6-of-9 variant), setting B at step 60, learning rate 4e-6.
- **Checkpoints kept locally** in `sync_comm/results/s3_rl_models`: the final checkpoint of the five `mean` runs.

Code: objective `mean` in `rl_objectives.py`; launcher `ops/mean_launch.sh`; results `sync_comm/results/s3_mean`. The one-page
summary of all four objectives is `OBJECTIVES_SUMMARY.pdf` (source `viz/build_summary.py`).
