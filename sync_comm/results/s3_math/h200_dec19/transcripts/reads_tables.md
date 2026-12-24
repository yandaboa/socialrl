Teams read per checkpoint: 88 (the same problems, team 0 of each; Counter({'easy': 30, 'hard': 29, 'medium': 29}))

**Per agent (share of the agents read)**

| | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| carried out the method it claimed | 0.62 | 0.65 | 0.58 | 0.63 | 0.62 |
| carried out a different method | 0.31 | 0.32 | 0.31 | 0.35 | 0.33 |
| no real method | 0.07 | 0.03 | 0.11 | 0.02 | 0.05 |
| work is sound | 0.26 | 0.44 | 0.35 | 0.48 | 0.34 |
| real mathematics with an error | 0.57 | 0.51 | 0.54 | 0.47 | 0.55 |
| nonsense (invented facts, method does not apply) | 0.16 | 0.05 | 0.11 | 0.05 | 0.11 |
| ignored teammates | 0.00 | 0.02 | 0.00 | 0.00 | 0.01 |
| only acknowledged them | 0.62 | 0.70 | 0.78 | 0.87 | 0.93 |
| changed method because of them | 0.23 | 0.07 | 0.07 | 0.08 | 0.03 |
| checked its answer against theirs | 0.06 | 0.10 | 0.06 | 0.04 | 0.02 |
| adopted a teammate's answer | 0.09 | 0.11 | 0.09 | 0.01 | 0.01 |
| answer derived | 0.58 | 0.64 | 0.61 | 0.71 | 0.56 |
| answer guessed | 0.29 | 0.14 | 0.35 | 0.10 | 0.27 |
| cut off | 0.11 | 0.17 | 0.02 | 0.14 | 0.11 |
| degenerate ending | 0.02 | 0.05 | 0.02 | 0.05 | 0.05 |

**Per team**

| | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| some agent correct | 0.51 | 0.64 | 0.58 | 0.65 | 0.68 |
| distinct methods carried out (reader) | 1.82 | 1.75 | 1.56 | 2.01 | 1.80 |
| approaches counted by the training judge, same teams | 2.16 | 2.07 | 3.14 | 1.98 | 1.56 |
| distinct methods among correct agents, teams with 1+ correct (reader) | 1.16 | 1.38 | 1.08 | 1.37 | 1.07 |
| two agents, different names, same computation | 0.93 | 0.90 | 0.91 | 0.86 | 0.89 |
| agents with a decorative method name | 1.10 | 0.97 | 1.20 | 0.89 | 0.91 |
| board: claims only | 0.00 | 0.10 | 0.01 | 0.09 | 0.24 |
| board: claims and reports | 0.26 | 0.36 | 0.53 | 0.58 | 0.62 |
| board: a message changed what someone did | 0.74 | 0.53 | 0.45 | 0.33 | 0.14 |

**Why a team failed (share of the failed teams read)**

| | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| arithmetic_slip | 0.02 | 0.06 | 0.05 | 0.00 | 0.07 |
| converged_on_wrong_answer | 0.37 | 0.28 | 0.54 | 0.39 | 0.14 |
| hard_problem_no_progress | 0.02 | 0.03 | 0.03 | 0.06 | 0.04 |
| nonsense_methods | 0.14 | 0.06 | 0.11 | 0.00 | 0.29 |
| ran_out_of_budget | 0.02 | 0.22 | 0.00 | 0.13 | 0.07 |
| wrong_setup | 0.19 | 0.06 | 0.03 | 0.19 | 0.18 |
| failed teams read | 43 | 32 | 37 | 31 | 28 |

Distinct methods carried out, hard problems: SFT start 2.03; Diversity 100 1.72; Diversity 200 1.69; MARL 100 2.21; MARL 200 2.14

Distinct methods carried out, medium problems: SFT start 1.69; Diversity 100 1.72; Diversity 200 1.48; MARL 100 1.83; MARL 200 1.69

Distinct methods carried out, easy problems: SFT start 1.73; Diversity 100 1.80; Diversity 200 1.50; MARL 100 2.00; MARL 200 1.57
