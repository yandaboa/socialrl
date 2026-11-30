### Team success by eval split (Experiment A)

| policy | d1 | d3 | d6 | d9 | depth3 | b4 | b2 | irregular | source |
|---|---|---|---|---|---|---|---|---|---|
| pretrained Qwen3-1.7B | 0.09 ±0.02 | 0.40 ±0.03 | 0.63 ±0.03 | 1.00 ±0.00 | 0.09 ±0.02 | 0.12 ±0.02 | 0.29 ±0.03 | 0.12 ±0.02 | 200 mazes per split |
| team reward, trained at 9/9 | 0.09 ±0.02 | 0.40 ±0.03 | 0.63 ±0.03 | 1.00 ±0.00 | 0.10 ±0.02 | 0.12 ±0.02 | 0.29 ±0.03 | 0.12 ±0.02 | final checkpoint (step 40, 200 mazes per split) |
| poly, trained at 9/9 | 0.40 ±0.03 | 0.81 ±0.03 | 0.98 ±0.01 | 1.00 ±0.00 | 0.43 ±0.04 | 0.34 ±0.03 | 0.69 ±0.03 | 0.41 ±0.03 | final checkpoint (step 200, 200 mazes per split) |
| div (λ=0.5), trained at 9/9 | 0.32 ±0.03 | 0.80 ±0.03 | 0.99 ±0.01 | 1.00 ±0.00 | 0.01 ±0.01 | 0.38 ±0.03 | 0.67 ±0.03 | 0.41 ±0.03 | final checkpoint (step 160, 200 mazes per split) |
| team reward, trained at 1/9 | 0.17 ±0.03 | 0.57 ±0.04 | 0.80 ±0.03 | 0.98 ±0.01 | 0.07 ±0.02 | 0.21 ±0.03 | 0.49 ±0.04 | 0.18 ±0.03 | final checkpoint (step 20, 200 mazes per split) |
| scripted: non-redundant assignment | 0.43 | 0.88 | 1.00 | 1.00 | 0.38 | 0.46 | 1.00 | 0.51 | 2000 mazes per split |
| scripted: independent random | 0.39 | 0.79 | 0.99 | 1.00 | 0.39 | 0.42 | 0.69 | 0.40 | 2000 mazes per split |
| scripted: all take the same path | 0.11 | 0.33 | 0.66 | 1.00 | 0.10 | 0.12 | 0.24 | 0.13 | 2000 mazes per split |

### Diversity and coordination on `d1`

| policy | agent success | unique dead ends | unique root branches | successful-strategy coverage | path overlap | choice entropy (bits) | agent MI (bits) | turns/agent | tokens/agent | invalid actions/agent |
|---|---|---|---|---|---|---|---|---|---|---|
| pretrained Qwen3-1.7B | 0.09 | 1.01 | 1.00 | 0.02 | 0.99 | -0.00 | 0.00 | 19.9 | 348 | 0.03 |
| team reward, trained at 9/9 | 0.09 | 1.01 | 1.00 | 0.02 | 0.99 | 0.01 | 0.00 | 20.0 | 349 | 0.01 |
| poly, trained at 9/9 | 0.11 | 3.33 | 2.43 | 0.10 | 0.19 | 1.58 | 0.00 | 17.7 | 447 | 7.10 |
| div (λ=0.5), trained at 9/9 | 0.09 | 3.36 | 2.48 | 0.08 | 0.17 | 1.57 | 0.01 | 22.6 | 414 | 2.25 |
| team reward, trained at 1/9 | 0.07 | 1.70 | 1.93 | 0.04 | 0.42 | 1.16 | 0.01 | 21.1 | 399 | 1.17 |
