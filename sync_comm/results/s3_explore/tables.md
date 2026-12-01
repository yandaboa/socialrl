## SFT training

| Run | Histories | Updates | Train loss: update 1 / 10 / 25 / 50 | Validation loss: update 0 / 10 / 25 / 50 | Supervised tokens per update | Pack occupancy | Histories per update | Distinct histories seen | Minutes |
|---|---|---|---|---|---|---|---|---|---|
| Team | 2,048 | 50 | 0.497 / 0.024 / 0.004 / 0.002 | 0.456 / 0.018 / 0.003 / 0.002 | 72,906 | 96.5% | 42.1 | 2,048 | 9 |
| Solo | 2,048 | 50 | 0.126 / 0.003 / 0.001 / 0.001 | 0.110 / 0.003 / 0.001 / 0.001 | 90,043 | 95.7% | 22.0 | 1,102 | 10 |

## Evaluation: Depth 2 (held-out trees at the SFT depth; 121 rooms, 9 dead ends)

32 held-out trees x 6 seeds = 192 team attempts per row, 4 explorers, temperature 0.7; mean ± standard error over the six seed means.

| Policy and condition | Team success (%) | Token efficiency | Tokens per team | Moves per team | Invalid tool calls (%) | Distinct first doors | Exit's first door entered (%) | Room overlap | Explorers out of tokens | Furthest progress to exit |
|---|---|---|---|---|---|---|---|---|---|---|
| Base model, messaging on | 17.2 ± 1.1 | 0.46 ± 0.04 | 12,329 | 126 | 6.5 | 1.01 | 32 | 0.685 | 0.21 | 27% |
| Solo SFT, best of 4 (no messaging) | 100.0 ± 0.0 | 5.08 ± 0.19 | 6,495 | 193 | 0.0 | 2.40 | 82 | 0.330 | 0.00 | 100% |
| Team SFT, messaging on | 99.5 ± 0.5 | 4.37 ± 0.27 | 7,608 | 166 | 0.0 | 2.80 | 91 | 0.213 | 0.02 | 100% |
| Team SFT, deliveries dropped | 100.0 ± 0.0 | 3.90 ± 0.22 | 8,542 | 211 | 0.0 | 2.38 | 78 | 0.355 | 0.00 | 100% |
| Team SFT, messaging removed | 94.3 ± 1.0 | 2.79 ± 0.18 | 11,251 | 175 | 39.7 | 2.15 | 72 | 0.289 | 0.22 | 97% |

Communication (conditions with the messaging tools):

| Policy and condition | Messages per team | Claims | Reports | In the two templates (%) | Delivered copies read (%) | Duplicate claims (%) | Claimer enters its branch (%) | Entries after reading a teammate's claim there (%) | ...into a door no read claim named (%) | False reports (%) | Backs out after a report of its branch (%) | First door: 1st / 2nd / 3rd listed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Base model, messaging on | 68.3 | 0.0 | 0.0 | 0 | 89 | n/a | n/a | 0 | n/a | n/a | n/a | 100 / 0 / 0 |
| Team SFT, messaging on | 18.8 | 13.5 | 5.3 | 100 | 100 | 31 | 100 | 53 | 44 | 3 | 96 | 30 / 35 / 35 |
| Team SFT, deliveries dropped | 21.4 | 14.5 | 6.8 | 100 | n/a | 26 | 100 | 0 | n/a | 0 | n/a | 36 / 28 / 36 |

Team success (%) by which listed door at the first fork leads to the exit (number of attempts in brackets):

| Policy and condition | 1st listed door | 2nd | 3rd |
|---|---|---|---|
| Base model, messaging on | 48 (60) | 6 (54) | 1 (78) |
| Solo SFT, best of 4 (no messaging) | 100 (60) | 100 (54) | 100 (78) |
| Team SFT, messaging on | 100 (60) | 98 (54) | 100 (78) |
| Team SFT, deliveries dropped | 100 (60) | 100 (54) | 100 (78) |
| Team SFT, messaging removed | 98 (60) | 93 (54) | 92 (78) |

Paired differences in team success over the six seed means (uncorrected two-sided t test):

| Comparison | Difference (points) | d_z | p |
|---|---|---|---|
| Team SFT: messaging on vs removed | +5.2 | 2.04 | 0.004 |
| Team SFT: messaging on vs deliveries dropped | -0.5 | -0.41 | 0.363 |
| Team SFT with messaging vs solo SFT best of 4 | -0.5 | -0.41 | 0.363 |
| Team SFT vs base model, messaging on | +82.3 | 32.25 | 0.000 |

## Evaluation: Depth 3 (deeper transfer; 391 rooms, 27 dead ends)

32 held-out trees x 6 seeds = 192 team attempts per row, 4 explorers, temperature 0.7; mean ± standard error over the six seed means.

| Policy and condition | Team success (%) | Token efficiency | Tokens per team | Moves per team | Invalid tool calls (%) | Distinct first doors | Exit's first door entered (%) | Room overlap | Explorers out of tokens | Furthest progress to exit |
|---|---|---|---|---|---|---|---|---|---|---|
| Base model, messaging on | 6.8 ± 1.3 | 0.19 ± 0.04 | 11,925 | 155 | 4.7 | 1.00 | 28 | 0.680 | 0.25 | 18% |
| Solo SFT, best of 4 (no messaging) | 76.6 ± 4.1 | 1.38 ± 0.16 | 18,735 | 553 | 0.0 | 2.37 | 78 | 0.300 | 0.94 | 82% |
| Team SFT, messaging on | 73.4 ± 3.6 | 1.26 ± 0.11 | 19,451 | 429 | 0.1 | 2.78 | 96 | 0.162 | 1.06 | 86% |
| Team SFT, deliveries dropped | 66.1 ± 2.7 | 1.10 ± 0.07 | 19,897 | 489 | 0.0 | 2.32 | 76 | 0.293 | 1.35 | 77% |
| Team SFT, messaging removed | 45.3 ± 2.2 | 0.61 ± 0.04 | 24,557 | 372 | 41.4 | 2.16 | 68 | 0.208 | 2.17 | 60% |

Communication (conditions with the messaging tools):

| Policy and condition | Messages per team | Claims | Reports | In the two templates (%) | Delivered copies read (%) | Duplicate claims (%) | Claimer enters its branch (%) | Entries after reading a teammate's claim there (%) | ...into a door no read claim named (%) | False reports (%) | Backs out after a report of its branch (%) | First door: 1st / 2nd / 3rd listed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Base model, messaging on | 46.7 | 0.0 | 0.0 | 0 | 89 | n/a | n/a | 0 | n/a | n/a | n/a | 100 / 0 / 0 |
| Team SFT, messaging on | 43.3 | 26.3 | 17.0 | 100 | 100 | 17 | 100 | 34 | 51 | 7 | 86 | 32 / 35 / 34 |
| Team SFT, deliveries dropped | 48.4 | 29.6 | 18.9 | 100 | n/a | 16 | 100 | 0 | n/a | 3 | n/a | 39 / 27 / 34 |

Team success (%) by which listed door at the first fork leads to the exit (number of attempts in brackets):

| Policy and condition | 1st listed door | 2nd | 3rd |
|---|---|---|---|
| Base model, messaging on | 24 (54) | 0 (72) | 0 (66) |
| Solo SFT, best of 4 (no messaging) | 65 (54) | 83 (72) | 79 (66) |
| Team SFT, messaging on | 85 (54) | 65 (72) | 73 (66) |
| Team SFT, deliveries dropped | 69 (54) | 58 (72) | 73 (66) |
| Team SFT, messaging removed | 56 (54) | 40 (72) | 42 (66) |

Paired differences in team success over the six seed means (uncorrected two-sided t test):

| Comparison | Difference (points) | d_z | p |
|---|---|---|---|
| Team SFT: messaging on vs removed | +28.1 | 3.35 | 0.000 |
| Team SFT: messaging on vs deliveries dropped | +7.3 | 0.56 | 0.230 |
| Team SFT with messaging vs solo SFT best of 4 | -3.1 | -0.20 | 0.644 |
| Team SFT vs base model, messaging on | +66.7 | 7.42 | 0.000 |

## Tie-break in the demonstrations: random (used) vs first listed door (the spec's proposal)

| Team SFT policy and condition | Attempts | Team success (%) | Tokens per team | Moves per team | Distinct first doors | Exit's first door entered (%) | Duplicate claims (%) | Room overlap | First door: 1st / 2nd / 3rd listed |
|---|---|---|---|---|---|---|---|---|---|
| Random tie-break (main run), messaging on, depth 2 | 192 (6 seeds) | 99.5 ± 0.5 | 7,608 | 166 | 2.80 | 91 | 31 | 0.213 | 30 / 35 / 35 |
| First-listed tie-break, messaging on, depth 2 | 192 (6 seeds) | 99.0 ± 0.7 | 11,751 | 242 | 2.16 | 65 | 55 | 0.397 | 26 / 69 / 5 |
| Random tie-break (main run), messaging removed, depth 2 | 192 (6 seeds) | 94.3 ± 1.0 | 11,251 | 175 | 2.15 | 72 | n/a | 0.289 | 37 / 27 / 35 |
| First-listed tie-break, messaging removed, depth 2 | 192 (6 seeds) | 91.7 ± 0.7 | 19,510 | 475 | 1.08 | 33 | n/a | 0.709 | 98 / 0 / 2 |
| Random tie-break (main run), messaging on, depth 3 | 192 (6 seeds) | 73.4 ± 3.6 | 19,451 | 429 | 2.78 | 96 | 17 | 0.162 | 32 / 35 / 34 |

## Team-SFT checkpoints on the depth-2 development trees (messaging on)

| SFT updates | Team success (%) | Tokens per team | Invalid tool calls (%) | Messages per team | In the two templates (%) | Delivered copies read (%) | Duplicate claims (%) | Claimer enters its branch (%) | False reports (%) |
|---|---|---|---|---|---|---|---|---|---|
| 10 | 91.1 ± 1.9 | 13,581 | 1.6 | 42.8 | 85 | 96 | 30 | 94 | 5 |
| 25 | 100.0 ± 0.0 | 7,788 | 0.0 | 18.0 | 100 | 99 | 28 | 100 | 1 |

## Team SFT at depth 3: what goes with failure

- Teams in which some explorer sent a false exhaustion report: success 56% of 100; teams with none: 92% of 92.
- Teams that entered the exit's door at the first fork: success 76% of 184; teams that did not: 12% of 8.
- Failed teams (51): 4.0 of 4 explorers out of tokens on average; furthest explorer reached 49% of the way to the exit; 86% had a false report.
