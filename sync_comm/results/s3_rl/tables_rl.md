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
