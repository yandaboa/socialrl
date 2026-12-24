
**Setting A, one exit, allowance 4,000 (out of distribution).** Team success, %. SFT start: 97.9.
| Arm | seed 1 | seed 2 | seed 3 | seed 4 | mean | min–max | seeds |
|---|---|---|---|---|---|---|---|
| Normal MARL | 33.9 | 0.0 | 55.7 | 0.0 | 22.4 | 0.0–55.7 | 4 |
| Average success | 38.0 | 54.2 | 49.5 | 63.5 | 51.3 | 38.0–63.5 | 4 |
| Polychromic (product) | 86.5 | 76.0 | 83.3 | 67.7 | 78.4 | 67.7–86.5 | 4 |
| Sum | 39.1 | 64.1 | 87.5 | 82.8 | 68.4 | 39.1–87.5 | 4 |

**Setting A, one exit, allowance 2,500 (out of distribution).** Team success, %. SFT start: 68.8.
| Arm | seed 1 | seed 2 | seed 3 | seed 4 | mean | min–max | seeds |
|---|---|---|---|---|---|---|---|
| Normal MARL | 31.2 | 0.0 | 39.6 | 0.0 | 17.7 | 0.0–39.6 | 4 |
| Average success | 33.3 | 35.4 | 35.4 | 40.1 | 36.1 | 33.3–40.1 | 4 |
| Polychromic (product) | 71.4 | 61.5 | 67.2 | 56.8 | 64.2 | 56.8–71.4 | 4 |
| Sum | 39.6 | 52.6 | 86.5 | 68.8 | 61.8 | 39.6–86.5 | 4 |

**Setting A, every dead end an exit (as in training).** Team success, %. SFT start: 100.0.
| Arm | seed 1 | seed 2 | seed 3 | seed 4 | mean | min–max | seeds |
|---|---|---|---|---|---|---|---|
| Normal MARL | 100.0 | 0.0 | 100.0 | 0.0 | 50.0 | 0.0–100.0 | 4 |
| Average success | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0–100.0 | 4 |
| Polychromic (product) | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0–100.0 | 4 |
| Sum | 97.4 | 100.0 | 100.0 | 100.0 | 99.3 | 97.4–100.0 | 4 |

**Setting B, no exit behind the easy family (out of distribution).** Team success, %. SFT start: 45.8.
| Arm | seed 1 | seed 2 | seed 3 | seed 4 | mean | min–max | seeds |
|---|---|---|---|---|---|---|---|
| Normal MARL | 70.3 / 0.0† | – | 48.4 | 8.9 | 31.9 | 0.0–70.3 | 4 |
| Average success | 61.5 | 6.2 | 60.9 | 69.8 | 49.6 | 6.2–69.8 | 4 |
| Polychromic (product) | 100.0 | 99.5 | 100.0 | 99.0 | 99.6 | 99.0–100.0 | 4 |
| Sum | 98.4 | 100.0 | 100.0 | 92.7 | 97.8 | 92.7–100.0 | 4 |

**Setting B, one exit (out of distribution).** Team success, %. SFT start: 44.3.
| Arm | seed 1 | seed 2 | seed 3 | seed 4 | mean | min–max | seeds |
|---|---|---|---|---|---|---|---|
| Normal MARL | 14.6 / 0.0† | – | 32.3 | 15.6 | 15.6 | 0.0–32.3 | 4 |
| Average success | 28.6 | 33.9 | 47.9 | 34.9 | 36.3 | 28.6–47.9 | 4 |
| Polychromic (product) | 69.8 | 69.8 | 75.0 | 63.5 | 69.5 | 63.5–75.0 | 4 |
| Sum | 50.5 | 71.9 | 78.6 | 64.6 | 66.4 | 50.5–78.6 | 4 |

**Setting B, as in training.** Team success, %. SFT start: 100.0.
| Arm | seed 1 | seed 2 | seed 3 | seed 4 | mean | min–max | seeds |
|---|---|---|---|---|---|---|---|
| Normal MARL | 86.5 / 0.0† | – | 97.9 | 79.7 | 66.0 | 0.0–97.9 | 4 |
| Average success | 96.4 | 99.5 | 100.0 | 100.0 | 99.0 | 96.4–100.0 | 4 |
| Polychromic (product) | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0–100.0 | 4 |
| Sum | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0–100.0 | 4 |

† setting B, normal MARL: seed 1 was run twice (from the first SFT run and, marked †, from the rebuilt SFT checkpoint that all other setting-B runs start from).

Notes on seeds 3 and 4 (run Dec 9 on MI355X, same configs and start checkpoints as seeds 1 and 2; setting B diversity count over arithmetic families):
- Setting A, normal MARL, seed 3 was stopped at step 50 of 75: the run crashed three times and slowed to about 4 minutes per step. All other new runs reached their planned step (A: 75, B: 60) with no restart.
- Setting A, normal MARL, seed 4 collapsed (no agent exits in any test; the 192 evaluation episodes end in 6 seconds), as seed 2 did.
