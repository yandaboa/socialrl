### Team success by eval split (Experiment B)

| policy | id | easy_blocked | sparse | difficulty | compositional | force_add | force_mul | force_mod | source |
|---|---|---|---|---|---|---|---|---|---|
| pretrained Qwen3-1.7B | 0.52 ±0.04 | 0.25 ±0.03 | 0.06 ±0.02 | 0.30 ±0.03 | 0.51 ±0.04 | 0.81 ±0.03 | 0.55 ±0.04 | 0.27 ±0.03 | 200 mazes per split |
| team reward, all exits open | 0.76 ±0.03 | 0.41 ±0.03 | 0.06 ±0.02 | 0.41 ±0.03 | 0.70 ±0.03 | 0.95 ±0.02 | 0.49 ±0.04 | 0.76 ±0.03 | final checkpoint (step 120, 200 mazes per split) |
| div (λ=0.5, strategy = family), all exits open | 0.95 ±0.01 | 0.91 ±0.02 | 0.28 ±0.03 | 0.60 ±0.03 | 0.95 ±0.02 | 0.85 ±0.02 | 0.81 ±0.03 | 0.94 ±0.02 | final checkpoint (step 140, 200 mazes per split) |

### Diversity and coordination on `id`

| policy | agent success | unique dead ends | unique root branches | successful-strategy coverage | path overlap | choice entropy (bits) | agent MI (bits) | turns/agent | tokens/agent | invalid actions/agent |
|---|---|---|---|---|---|---|---|---|---|---|
| pretrained Qwen3-1.7B | 0.46 | 0.53 | 1.00 | 0.17 | 0.95 | -0.00 | 0.00 | 18.4 | 341 | 0.04 |
| team reward, all exits open | 0.60 | 0.76 | 1.00 | 0.25 | 0.91 | -0.00 | 0.00 | 24.0 | 414 | 0.00 |
| div (λ=0.5, strategy = family), all exits open | 0.68 | 2.18 | 2.37 | 0.58 | 0.23 | 1.58 | 0.00 | 16.2 | 354 | 4.26 |

### Which family teams end up in, and door accuracy (`id` split)

| policy | share of agents ending in add / mul / mod branch | door attempts correct: add / mul / mod | forced-branch completion: add / mul / mod |
|---|---|---|---|
| pretrained Qwen3-1.7B | 0.38 / 0.29 / 0.33 | 0.49 / 0.19 / 0.04 | 0.79 / 0.47 / 0.16 |
| team reward, all exits open | 0.38 / 0.29 / 0.34 | 0.61 / 0.17 / 0.38 | 0.88 / 0.41 / 0.55 |
| div (λ=0.5, strategy = family), all exits open | 0.26 / 0.35 / 0.39 | 0.31 / 0.37 / 0.42 | 0.68 / 0.60 / 0.77 |
