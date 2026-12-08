
## Average success arm (`s3m_acc_os_s1`): 135 training steps

Seconds per step (mean): gen 107, old_log_prob 7, update_actor 29, update_weights 5, step 149

Evaluation on held-out Polaris, band (96):

| step | teams | team any-correct | agent accuracy | tokens/agent | ended in allowance |
|---|---|---|---|---|---|
| 0 | 96 | 0.531 | 0.284 | 3142 | 0.75 |
| 10 | 96 | 0.625 | 0.354 | 3270 | 0.75 |
| 20 | 96 | 0.667 | 0.406 | 4010 | 0.62 |
| 30 | 96 | 0.635 | 0.440 | 4465 | 0.51 |
| 40 | 96 | 0.740 | 0.430 | 4597 | 0.47 |
| 50 | 96 | 0.677 | 0.458 | 4532 | 0.51 |
| 60 | 96 | 0.760 | 0.510 | 4834 | 0.45 |
| 70 | 96 | 0.802 | 0.510 | 4934 | 0.40 |
| 80 | 96 | 0.729 | 0.456 | 4892 | 0.40 |
| 90 | 96 | 0.812 | 0.492 | 5180 | 0.35 |
| 100 | 96 | 0.740 | 0.469 | 5354 | 0.36 |
| 110 | 96 | 0.781 | 0.526 | 4981 | 0.40 |
| 120 | 96 | 0.781 | 0.521 | 4865 | 0.43 |
| 130 | 96 | 0.823 | 0.555 | 4956 | 0.39 |

Evaluation on MATH-500 (100):

| step | teams | team any-correct | agent accuracy | tokens/agent | ended in allowance |
|---|---|---|---|---|---|
| 0 | 100 | 0.860 | 0.755 | 1568 | 0.92 |
| 10 | 100 | 0.920 | 0.797 | 1753 | 0.91 |
| 20 | 100 | 0.910 | 0.828 | 1895 | 0.88 |
| 30 | 100 | 0.960 | 0.838 | 2019 | 0.87 |
| 40 | 100 | 0.960 | 0.868 | 2187 | 0.84 |
| 50 | 100 | 0.970 | 0.873 | 2417 | 0.81 |
| 60 | 100 | 0.970 | 0.890 | 2609 | 0.75 |
| 70 | 100 | 0.950 | 0.873 | 2528 | 0.78 |
| 80 | 100 | 0.950 | 0.887 | 2331 | 0.80 |
| 90 | 100 | 0.960 | 0.875 | 2721 | 0.74 |
| 100 | 100 | 0.960 | 0.895 | 2692 | 0.76 |
| 110 | 100 | 0.960 | 0.897 | 2525 | 0.77 |
| 120 | 100 | 0.960 | 0.895 | 2662 | 0.77 |
| 130 | 100 | 0.980 | 0.910 | 2636 | 0.76 |

Training batches (band problems), per 20 steps; 'trained on' = the 8 problems kept each step:

| steps | rolled-out teams: any-correct | agent accuracy | trained-on teams: any-correct | agent accuracy | reward | tokens/agent | ended in allowance |
|---|---|---|---|---|---|---|---|
| 0–19 | 0.58 | 0.34 | 0.53 | 0.28 | 0.246 | 3737 | 0.65 |
| 20–39 | 0.69 | 0.42 | 0.60 | 0.32 | 0.266 | 4762 | 0.46 |
| 40–59 | 0.76 | 0.49 | 0.60 | 0.31 | 0.258 | 5147 | 0.38 |
| 60–79 | 0.76 | 0.49 | 0.59 | 0.30 | 0.244 | 5275 | 0.33 |
| 80–99 | 0.78 | 0.50 | 0.63 | 0.31 | 0.255 | 5333 | 0.32 |
| 100–119 | 0.78 | 0.51 | 0.62 | 0.31 | 0.253 | 5134 | 0.35 |
| 120–139 | 0.80 | 0.51 | 0.64 | 0.30 | 0.251 | 5172 | 0.32 |

Oversampling, per 20 steps:

| steps | problems rolled out per step | dropped: all teams fail | dropped: all teams succeed | steps needing a second wave | rollout wait (s) |
|---|---|---|---|---|---|
| 0–19 | 14.5 | 6.9% | 17.6% | 2 | 91 |
| 20–39 | 14.5 | 2.4% | 26.6% | 2 | 86 |
| 40–59 | 15.9 | 3.1% | 43.4% | 10 | 110 |
| 60–79 | 16.7 | 2.1% | 45.2% | 11 | 124 |
| 80–99 | 16.8 | 2.4% | 45.8% | 13 | 116 |
| 100–119 | 16.3 | 1.8% | 44.8% | 10 | 105 |
| 120–139 | 18.1 | 2.9% | 49.3% | 12 | 119 |

All steps: 2166 problems rolled out, 3.0% dropped as all-fail, 39.3% as all-succeed.

## Diversity arm (`s3m_poly_os_s1`): 120 training steps

Seconds per step (mean): gen 123, old_log_prob 6, update_actor 27, update_weights 5, step 163

Evaluation on held-out Polaris, band (96):

| step | teams | team any-correct | agent accuracy | tokens/agent | ended in allowance | distinct approaches among correct |
|---|---|---|---|---|---|---|
| 0 | 96 | 0.510 | 0.294 | 3051 | 0.75 | 0.76 |
| 10 | 96 | 0.500 | 0.294 | 3421 | 0.69 | 0.75 |
| 20 | 96 | 0.562 | 0.346 | 3708 | 0.64 | 0.78 |
| 30 | 96 | 0.667 | 0.372 | 3721 | 0.66 | 0.91 |
| 40 | 96 | 0.542 | 0.328 | 3603 | 0.66 | 0.71 |
| 50 | 96 | 0.667 | 0.401 | 3885 | 0.62 | 0.95 |
| 60 | 96 | 0.573 | 0.383 | 4627 | 0.51 | 0.82 |
| 70 | 96 | 0.688 | 0.419 | 4573 | 0.51 | 0.89 |
| 80 | 96 | 0.688 | 0.438 | 4286 | 0.56 | 1.05 |
| 90 | 96 | 0.698 | 0.451 | 4400 | 0.57 | 0.93 |
| 100 | 96 | 0.771 | 0.474 | 4553 | 0.52 | 1.05 |
| 110 | 96 | 0.781 | 0.487 | 4825 | 0.44 | 0.96 |
| 120 | 96 | 0.729 | 0.477 | 4774 | 0.42 | 0.93 |

Evaluation on MATH-500 (100):

| step | teams | team any-correct | agent accuracy | tokens/agent | ended in allowance | distinct approaches among correct |
|---|---|---|---|---|---|---|
| 0 | 100 | 0.870 | 0.760 | 1492 | 0.94 | 1.52 |
| 10 | 100 | 0.910 | 0.770 | 1647 | 0.89 | 1.40 |
| 20 | 100 | 0.930 | 0.807 | 1730 | 0.88 | 1.53 |
| 30 | 100 | 0.940 | 0.818 | 1775 | 0.86 | 1.47 |
| 40 | 100 | 0.920 | 0.823 | 1713 | 0.91 | 1.45 |
| 50 | 100 | 0.960 | 0.825 | 1944 | 0.87 | 1.53 |
| 60 | 100 | 0.960 | 0.843 | 2100 | 0.85 | 1.50 |
| 70 | 100 | 0.950 | 0.855 | 2132 | 0.84 | 1.42 |
| 80 | 100 | 0.940 | 0.825 | 1865 | 0.88 | 1.53 |
| 90 | 100 | 0.960 | 0.845 | 1893 | 0.90 | 1.50 |
| 100 | 100 | 0.960 | 0.845 | 2080 | 0.87 | 1.40 |
| 110 | 100 | 0.970 | 0.830 | 2166 | 0.85 | 1.45 |
| 120 | 100 | 0.950 | 0.880 | 2183 | 0.83 | 1.47 |

Training batches (band problems), per 20 steps; 'trained on' = the 8 problems kept each step:

| steps | rolled-out teams: any-correct | agent accuracy | trained-on teams: any-correct | agent accuracy | reward | tokens/agent | ended in allowance | distinct among correct |
|---|---|---|---|---|---|---|---|---|
| 0–19 | 0.56 | 0.32 | 0.53 | 0.27 | 0.090 | 3600 | 0.68 | 0.71 |
| 20–39 | 0.58 | 0.34 | 0.52 | 0.27 | 0.087 | 4058 | 0.59 | 0.69 |
| 40–59 | 0.60 | 0.35 | 0.52 | 0.26 | 0.083 | 4463 | 0.53 | 0.69 |
| 60–79 | 0.65 | 0.40 | 0.57 | 0.30 | 0.091 | 4652 | 0.51 | 0.75 |
| 80–99 | 0.69 | 0.43 | 0.62 | 0.32 | 0.092 | 4782 | 0.48 | 0.77 |
| 100–119 | 0.73 | 0.45 | 0.61 | 0.31 | 0.083 | 5040 | 0.40 | 0.73 |

Oversampling, per 20 steps:

| steps | problems rolled out per step | dropped: all teams fail | dropped: all teams succeed | steps needing a second wave | rollout wait (s) |
|---|---|---|---|---|---|
| 0–19 | 14.0 | 6.1% | 13.2% | 0 | 119 |
| 20–39 | 14.0 | 3.9% | 17.5% | 0 | 117 |
| 40–59 | 14.0 | 3.9% | 18.6% | 0 | 119 |
| 60–79 | 14.2 | 5.6% | 25.4% | 2 | 122 |
| 80–99 | 14.4 | 4.5% | 27.1% | 2 | 124 |
| 100–119 | 15.1 | 2.3% | 33.4% | 5 | 137 |

All steps: 1714 problems rolled out, 4.4% dropped as all-fail, 22.7% as all-succeed.

## Side by side on held-out Polaris, band (96 problems, 1 team each)

Each cell: average-success arm / diversity arm. The approach count of a team is the number of distinct approaches among its correct solutions, so a team with no correct agent counts 0 and the all-teams mean is below 1 whenever many teams fail.

| step | team any-correct | agent accuracy | correct agents per team | distinct correct approaches, all teams (0 if none correct) | same, teams with 1+ correct | same, teams with 2+ correct | teams with 2+ distinct correct approaches | tokens/agent |
|---|---|---|---|---|---|---|---|---|
| 0 | 0.531 / 0.510 | 0.284 / 0.294 | 1.14 / 1.18 | 0.80 / 0.76 | 1.51 / 1.49 | 1.84 / 1.78 | 0.19 / 0.17 | 3142 / 3051 |
| 10 | 0.625 / 0.500 | 0.354 / 0.294 | 1.42 / 1.18 | 0.93 / 0.75 | 1.48 / 1.50 | 1.69 / 1.76 | 0.23 / 0.19 | 3270 / 3421 |
| 20 | 0.667 / 0.562 | 0.406 / 0.346 | 1.62 / 1.39 | 0.86 / 0.78 | 1.30 / 1.39 | 1.49 / 1.52 | 0.16 / 0.16 | 4010 / 3708 |
| 30 | 0.635 / 0.667 | 0.440 / 0.372 | 1.76 / 1.49 | 0.82 / 0.91 | 1.30 / 1.36 | 1.38 / 1.56 | 0.18 / 0.18 | 4465 / 3721 |
| 40 | 0.740 / 0.542 | 0.430 / 0.328 | 1.72 / 1.31 | 1.04 / 0.71 | 1.41 / 1.31 | 1.58 / 1.43 | 0.19 / 0.15 | 4597 / 3603 |
| 50 | 0.677 / 0.667 | 0.458 / 0.401 | 1.83 / 1.60 | 0.98 / 0.95 | 1.45 / 1.42 | 1.53 / 1.56 | 0.24 / 0.21 | 4532 / 3885 |
| 60 | 0.760 / 0.573 | 0.510 / 0.383 | 2.04 / 1.53 | 0.99 / 0.82 | 1.30 / 1.44 | 1.39 / 1.53 | 0.19 / 0.18 | 4834 / 4627 |
| 70 | 0.802 / 0.688 | 0.510 / 0.419 | 2.04 / 1.68 | 1.06 / 0.89 | 1.32 / 1.29 | 1.45 / 1.41 | 0.22 / 0.17 | 4934 / 4573 |
| 80 | 0.729 / 0.688 | 0.456 / 0.438 | 1.82 / 1.75 | 1.01 / 1.05 | 1.39 / 1.53 | 1.56 / 1.75 | 0.21 / 0.24 | 4892 / 4286 |
| 90 | 0.812 / 0.698 | 0.492 / 0.451 | 1.97 / 1.80 | 1.11 / 0.93 | 1.37 / 1.33 | 1.56 / 1.47 | 0.22 / 0.19 | 5180 / 4400 |
| 100 | 0.740 / 0.771 | 0.469 / 0.474 | 1.88 / 1.90 | 0.95 / 1.05 | 1.28 / 1.36 | 1.35 / 1.50 | 0.18 / 0.21 | 5354 / 4553 |
| 110 | 0.781 / 0.781 | 0.526 / 0.487 | 2.10 / 1.95 | 1.01 / 0.96 | 1.29 / 1.23 | 1.39 / 1.30 | 0.18 / 0.15 | 4981 / 4825 |
| 120 | 0.781 / 0.729 | 0.521 / 0.477 | 2.08 / 1.91 | 0.99 / 0.93 | 1.27 / 1.27 | 1.35 / 1.33 | 0.18 / 0.16 | 4865 / 4774 |

Steps 30–120 pooled (10 evaluations per arm), difference diversity − average-success, paired by problem (± = standard error over problems; one training seed per arm, so this is noise of the evaluation only):

- team any-correct: average-success 0.746, diversity 0.680, difference -0.066 ± 0.020 (96 problems)
- agent accuracy: average-success 0.481, diversity 0.423, difference -0.058 ± 0.016 (96 problems)
- distinct correct approaches, all teams: average-success 0.997, diversity 0.919, difference -0.078 ± 0.035 (96 problems)
- teams with 2+ distinct correct approaches: average-success 0.197, diversity 0.181, difference -0.016 ± 0.017 (96 problems)
- tokens/agent: average-success 4863, diversity 4325, difference -539 ± 52 (96 problems)

## Side by side on MATH-500 (100 problems, 1 team each)

Each cell: average-success arm / diversity arm. The approach count of a team is the number of distinct approaches among its correct solutions, so a team with no correct agent counts 0 and the all-teams mean is below 1 whenever many teams fail.

| step | team any-correct | agent accuracy | correct agents per team | distinct correct approaches, all teams (0 if none correct) | same, teams with 1+ correct | same, teams with 2+ correct | teams with 2+ distinct correct approaches | tokens/agent |
|---|---|---|---|---|---|---|---|---|
| 0 | 0.860 / 0.870 | 0.755 / 0.760 | 3.02 / 3.04 | 1.49 / 1.52 | 1.73 / 1.75 | 1.77 / 1.78 | 0.46 / 0.49 | 1568 / 1492 |
| 10 | 0.920 / 0.910 | 0.797 / 0.770 | 3.19 / 3.08 | 1.54 / 1.40 | 1.67 / 1.54 | 1.72 / 1.59 | 0.51 / 0.42 | 1753 / 1647 |
| 20 | 0.910 / 0.930 | 0.828 / 0.807 | 3.31 / 3.23 | 1.42 / 1.53 | 1.56 / 1.65 | 1.58 / 1.67 | 0.38 / 0.48 | 1895 / 1730 |
| 30 | 0.960 / 0.940 | 0.838 / 0.818 | 3.35 / 3.27 | 1.58 / 1.47 | 1.65 / 1.56 | 1.67 / 1.60 | 0.45 / 0.41 | 2019 / 1775 |
| 40 | 0.960 / 0.920 | 0.868 / 0.823 | 3.47 / 3.29 | 1.57 / 1.45 | 1.64 / 1.58 | 1.65 / 1.60 | 0.47 / 0.40 | 2187 / 1713 |
| 50 | 0.970 / 0.960 | 0.873 / 0.825 | 3.49 / 3.30 | 1.62 / 1.53 | 1.67 / 1.59 | 1.69 / 1.65 | 0.49 / 0.44 | 2417 / 1944 |
| 60 | 0.970 / 0.960 | 0.890 / 0.843 | 3.56 / 3.37 | 1.45 / 1.50 | 1.49 / 1.56 | 1.51 / 1.59 | 0.35 / 0.42 | 2609 / 2100 |
| 70 | 0.950 / 0.950 | 0.873 / 0.855 | 3.49 / 3.42 | 1.50 / 1.42 | 1.58 / 1.49 | 1.59 / 1.51 | 0.42 / 0.39 | 2528 / 2132 |
| 80 | 0.950 / 0.940 | 0.887 / 0.825 | 3.55 / 3.30 | 1.49 / 1.53 | 1.57 / 1.63 | 1.58 / 1.66 | 0.41 / 0.42 | 2331 / 1865 |
| 90 | 0.960 / 0.960 | 0.875 / 0.845 | 3.50 / 3.38 | 1.46 / 1.50 | 1.52 / 1.56 | 1.55 / 1.59 | 0.38 / 0.40 | 2721 / 1893 |
| 100 | 0.960 / 0.960 | 0.895 / 0.845 | 3.58 / 3.38 | 1.43 / 1.40 | 1.49 / 1.46 | 1.50 / 1.49 | 0.38 / 0.37 | 2692 / 2080 |
| 110 | 0.960 / 0.970 | 0.897 / 0.830 | 3.59 / 3.32 | 1.40 / 1.45 | 1.46 / 1.49 | 1.46 / 1.53 | 0.35 / 0.36 | 2525 / 2166 |
| 120 | 0.960 / 0.950 | 0.895 / 0.880 | 3.58 / 3.52 | 1.38 / 1.47 | 1.44 / 1.55 | 1.44 / 1.57 | 0.34 / 0.42 | 2662 / 2183 |

Steps 30–120 pooled (10 evaluations per arm), difference diversity − average-success, paired by problem (± = standard error over problems; one training seed per arm, so this is noise of the evaluation only):

- team any-correct: average-success 0.960, diversity 0.951, difference -0.009 ± 0.008 (100 problems)
- agent accuracy: average-success 0.879, diversity 0.839, difference -0.040 ± 0.010 (100 problems)
- distinct correct approaches, all teams: average-success 1.488, diversity 1.472, difference -0.016 ± 0.035 (100 problems)
- teams with 2+ distinct correct approaches: average-success 0.404, diversity 0.403, difference -0.001 ± 0.022 (100 problems)
- tokens/agent: average-success 2469, diversity 1985, difference -484 ± 42 (100 problems)
