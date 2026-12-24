# Product or sum: two forms of the diversity objective

Analysis from Dec 8 2026. No new training runs; everything empirical is a replay of teams logged in earlier runs.

The two candidate team objectives, with `x` = average success of the team's agents and `y` = distinct approaches / team size:

- **A (product, the polychromic form):** `z = x · y`
- **B (sum):** `z = 0.5 · x + 0.5 · y`

The question: is there a better way to describe how they differ than "A is curved, B is a plane", and can A be read as an
automatic curriculum while B can leave diversity unoptimised when diversity is hard?

## Summary

1. **A is B squared minus a penalty on imbalance:** `x·y = ((x+y)/2)² − ((x−y)/2)²`. Locally A is a weighted sum whose weight
   on diversity is `x / (x + y)`, so it moves toward whichever of the two is scarce. B's weight is fixed at one half.
2. **Whether A is a curriculum depends on two implementation choices**, not on the formula alone:
   - *What is counted.* If only the approaches of correct agents count (our runs up to Dec 8), then `y ≤ x`, A always weighs
     diversity at least as much as B, and the two order teams identically apart from ties. If all approaches count (Poly-EPO,
     and our default since the evening of Dec 8), A is close to pure accuracy on hard problems and mostly diversity on easy
     ones, and B pays for diverse wrong answers.
   - *Whether the advantage is standardised per problem.* Standardising removes the magnitude of the score, and with it the
     "weight on diversity grows with accuracy" effect across problems. Without it that effect is real.
3. **"Diversity is too hard to be optimised" can be stated exactly:** diversity falls while the objective rises when
   `−ρκ > w_y / w_x`, where `κ` is how much easier accuracy is to move than diversity, `ρ` the alignment of their gradients, and
   `w_y / w_x` the objective's weight ratio (1 for B, `x/y` for A, 0 for plain average success).
4. **In our logs the two tasks sit in different regimes.** In the maze, accuracy and diversity conflict but diversity is the
   easy one to move. In math, diversity barely moves under any objective and there is no sign of strong conflict. Neither
   shows the combination that would starve diversity under B but not under A.

## 1. Geometry

**Identity.** With `s = (x + y) / 2` and `r = x − y`:

    A = x · y = s² − r² / 4        B = s

A is a saddle (a hyperbolic paraboloid): convex along the direction where both improve, concave along the direction that
trades one for the other. Its level sets are hyperbolas, B's are straight lines of slope −1. When the count is taken among
correct agents, `r ≥ 0` is the share of correct agents that add no new approach (redundancy), and A is B's objective squared
minus a penalty on redundancy.

**Local weights.** A's gradient is `(y, x)`. That is the gradient of `(1 − λ) x + λ y` with

    λ = x / (x + y)

so at every point A behaves like a weighted sum whose weight on diversity is the share of accuracy in the total. B is the
case `λ = 0.5` everywhere. In logarithms `log A = log x + log y`: A gives equal weight to relative gains, B to absolute ones.

**One family.** Both are power means `((x^p + y^p) / 2)^(1/p)`: B is `p = 1` (perfect substitutes, a fixed exchange rate between
accuracy and diversity), A is the limit `p → 0` (the geometric mean, up to a monotone transform), and `p → −∞` is `min(x, y)`.
A has no exchange-rate parameter: rescaling the diversity count does not change its optimum, while B's optimum depends on
the 0.5 / 0.5 choice and on the units of `y`.

## 2. What is counted changes the picture

We have used two counts for `y`:

| | Count | Used in |
|---|---|---|
| correct-only | distinct approaches among the agents with a correct answer | math runs up to Dec 8; maze "strategies" count |
| all approaches | distinct approaches among all agents, except solutions the judge marks as degenerate | Poly-EPO; our launcher default since the evening of Dec 8 |

In the math logs the two differ a lot: 1.92 approaches per team over all agents against 0.88 among correct ones, and teams
with no correct agent (36% of teams) still show 2.0 approaches on average.

### Correct-only count

Here `y ≤ x` always, and one correct agent gives `y = x`.

- A's weight on diversity `λ = x / (x + y)` runs from 0.5 (every correct agent distinct, where it equals B) to 0.8 (four
  correct agents, one approach). **A is never less diversity-seeking than B.**
- With `c` correct agents and `d` distinct approaches among them, A ranks teams by `c · d` and B by `c + d`. For teams of 4
  these two orders never contradict each other. They differ only in ties: A prefers (3, 3) to (4, 2), (3, 2) to (4, 1) and
  (2, 2) to (3, 1), which B ties; B prefers (4, 1) to (2, 2), which A ties.
- On logged teams the per-problem advantages nearly coincide: correlation 0.96 in math, 0.99 in the maze. They separate on
  easy problems, where A's advantage correlates 0.49 with accuracy and B's 0.74. A linear fit of the standardised advantage
  gives a diversity : accuracy weight of 1.8 for A and 1.0 for B.

### All-approaches count

Now `y` does not depend on `x`.

- `λ = x / (x + y)` runs from near 0 to 0.8. On a hard problem A is close to pure accuracy; on an easy one it is mostly
  diversity. This is the curriculum reading, and it is correct for this count.
- B pays for diversity without success: a team with no correct agent and four approaches scores 0.5 under B and 0 under A.
- The two orders now disagree on some pair of teams in 20–25% of problems.

Correlation of each objective's per-problem advantage with accuracy (math, Dec 8 diversity run; the Dec 5–6 run gives the same
within 0.03):

| Problems by mean agent accuracy | A | B |
|---|---|---|
| hard (below 0.2) | 0.94 | 0.59 |
| medium (0.2–0.8) | 0.78 | 0.79 |
| easy (above 0.8) | 0.34 | 0.61 |

The approach count itself varies just as much across teams on hard problems as on easy ones (spread 0.22, 0.21, 0.20). What
changes is how much of that variation reaches A's score, because the count is multiplied by accuracy: the score's correlation
with the approach count is 0.13 on hard problems, 0.41 on medium and 0.86 on easy ones.

## 3. Difficulty tilting

Steepest ascent in `(x, y)` is not what the policy does. It moves in parameter space, and what happens to `x` and `y` depends
on how easy each is to move and on whether moving one moves the other.

Let `g_x` and `g_y` be the parameter gradients of expected accuracy and expected diversity, and

    κ = |g_x| / |g_y|        how much easier accuracy is to move than diversity
    ρ = cos(g_x, g_y)        +1: improving one improves the other; −1: full conflict

A gradient step along `w_x g_x + w_y g_y` changes diversity by `|g_y|² (w_y + w_x ρ κ)`. So

    diversity falls while the objective rises   ⟺   −ρ κ  >  w_y / w_x

| Objective | Threshold on `−ρκ` |
|---|---|
| average success (no diversity term) | 0: any conflict lowers diversity |
| B | 1 |
| A | `x / y` |

With the correct-only count `x / y` is between 1 and 4, so the region where A loses diversity lies inside B's, and A has a
restoring force: as diversity is squeezed, `x / y` rises. It is capped at the team size, so A can be starved too. With the
all-approaches count `x / y` can be below 1: on hard problems A gives up diversity more readily than B does, and B's own risk
is the mirror image, buying cheap diversity at the cost of accuracy (accuracy falls under B when `−ρ / κ > 1`).

The same statement applies to accuracy with the roles swapped, so A protects whichever of the two is scarce and B protects
neither.

**Caveat.** For B the expected objective is linear, so this is exact. For A the expected product also contains the covariance
of accuracy and diversity across teams, which A additionally rewards; the condition above is its first-order part.

### The same thing per decision

An agent can copy an approach a teammate is already using (it succeeds with probability `p`) or try a different one
(probability `q`). The other three agents have `c` correct answers; trying something new pays when `q / p` exceeds:

| Objective | correct-only count (`d` approaches among the correct teammates) | all-approaches count (`k` approaches among the teammates) |
|---|---|---|
| average success | 1 | 1 |
| B | 0.5 | always pays (`1 + q > p`) |
| A | `d / (c + d + 1)`: 0.20 with three teammates correct on one approach, 0.43 with three on three | pays when `c + q (k + 1) > p k`: almost always once a teammate is correct; with none correct it needs `q / p > k / (k + 1)` |
| `div_len` as coded (half any-success + half count) | 0 once any teammate is correct | 0 |

`q / p` is the relative difficulty of the alternative approach, so each objective has a break-even hardness. Note that
`div_len` in our code (and `div` in the maze) uses any-success, not average success, so it is not B: failed exploration costs
it nothing once one agent is correct.

## 4. What the logs say

**Maze** (`s3_explore`; three objectives from one SFT checkpoint; training teams, first five steps → last five, two seeds):

| Setting | Objective | Accuracy change | Diversity change |
|---|---|---|---|
| B (math-gated doors) | average reward | +0.04, +0.06 | −0.16, −0.07 |
| B | A (strategies count) | +0.09, +0.10 | +0.39, +0.35 |
| B | coded `div` | +0.06, +0.12 | +0.25, +0.41 |
| A (every dead end an exit) | average reward | 0.00, −0.01 (starts at 1.00) | −0.47, −0.56 |

- Pure accuracy ascent lowers diversity, so `ρ < 0`. In setting A accuracy is saturated and the pressure comes from the token
  discount: entering one door together is cheaper.
- Diversity moves more than accuracy in every arm (accuracy starts near 0.9), so `κ < 1` and B's condition cannot be met.
  This fits the earlier finding that the two forms give the same result once they share a count.

**Math** (`s3_math`; diversity arm with the correct-only count; training teams, first quarter of steps → last quarter):

| Run | Accuracy | Diversity (correct-only) | Teams with 2+ correct that show 2+ approaches |
|---|---|---|---|
| Dec 8 (band, 120 steps) | 0.33 → 0.45 | 0.205 → 0.233 | 0.50 → 0.32 |
| Dec 5–6 (all of Polaris) | 0.33 → 0.42 | 0.201 → 0.215 | 0.47 → 0.38 |

- Under A, whose weights favour diversity about 1.8 : 1 with this count, accuracy still moved about four times more than
  diversity. If `ρ ≈ 0` that puts `κ` near 3: diversity is the stiff direction.
- There is no sign of strong conflict: the average-success arm did not lose diversity on held-out problems (0.197 against
  0.181 of teams with two or more distinct correct approaches, Dec 8).
- So in math the form of the objective is not what holds diversity back. The scenario "B never optimises diversity, A does"
  needs both a stiff diversity direction and conflict; the maze has the conflict, math has the stiffness, neither has both.

These numbers are rough: the problem mix shifts during a run under the filter, the 4B judge over-counts approaches, and there
is one seed per arm.

## 5. Standardising the advantage per problem

Our trainer computed a team's advantage as `(f − mean) / std` over the 8 teams of a problem (`team_grpo`). Poly-EPO and its
baseline use `f − mean` (`team_mean`, our default since the evening of Dec 8).

Dividing by the standard deviation gives every problem the same weight whatever its scores. That removes the cross-problem
part of the curriculum ("the diversity term matters more where accuracy is high") and scales up problems where the teams
differ only through the length discount. Without the division a problem weighs in proportion to the spread of its teams'
scores. Replayed on logged teams:

| | Standardised | Mean only |
|---|---|---|
| Normal MARL, unfiltered run: share of weight from problems where teams tie except for length | 23.1% | 1.4% |
| Diversity arm (all-approaches count): weight per hard / medium / easy problem | 1 / 1 / 1 | 0.08 / 0.15 / 0.17 |
| Diversity arm: share of weight on hard / medium / easy problems | 30 / 61 / 10% | 18 / 69 / 13% |
| Average success: share of weight on hard / medium / easy problems | 22 / 62 / 16% | 15 / 73 / 12% |

- **Length penalties are not blown up.** Exact ties are also removed by the per-arm filter (drop a problem when the score before
  the length discount is the same for all 8 teams), so the filter alone already fixes this; near-ties were at most 0.2% of
  problems. Inside a problem with mixed outcomes the balance between length and correctness does not change.
- **The curriculum across problems is real but mild:** an easy problem weighs about 2.1 times a hard one in the diversity arm
  (3.3 times with the correct-only count).
- **Rare successes on hard problems count less.** When one team scores and seven do not, the standardised advantage of that
  team is 2.47 in every arm. Without the division, relative to the arm's median problem, it is 2.1 times (normal MARL), 1.3
  times (average success) and 1.4 times (diversity). Diversity and average success shift weight away from hard problems by a
  similar amount, so that comparison stays fair.
- Raw advantage sizes differ between arms (median spread 0.38, 0.21 and 0.12). The optimiser absorbs a constant factor, so
  compare arms on shares, not on raw sizes.

## 6. What we changed, and what is still open

- The next batch (`s3_math/NEXT_BATCH.md`) uses the all-approaches count and the mean-only advantage in every arm, and adds a
  fourth arm that repeats the diversity arm with the standardised advantage.
- **Not measured: `ρ` and `κ` themselves.** Everything in section 4 infers them from how the logged averages moved. They can be
  measured directly by computing, on one batch, the gradient of an accuracy-only advantage and of a diversity-only advantage
  and logging their norms and cosine, at a few checkpoints.
- **Not run: B itself** (average success plus the count). The coded `div_len` uses any-success. Under the all-approaches count
  B's predicted failure is diverse wrong answers on hard problems, which the held-out hard stratum would show.

## Reproducing the numbers

All scripts read the logged teams of earlier runs (`teams/train_teams.jsonl`; the paths at the top of each script point at
this machine's copies).

| Script | What it prints |
|---|---|
| `s3_math/objective_forms.py RUN...` | A against B with the correct-only count: team distribution by (correct, distinct), correlations, fitted weights, trends |
| `s3_math/objective_forms_allcount.py RUN...` | the same comparison with the all-approaches count, by problem difficulty |
| `s3_explore/objective_forms.py` | every maze run's path in accuracy and diversity, and A against B on its teams |
| `s3_math/advantage_norm_replay.py` | share of advantage weight by problem type with and without the division by the standard deviation |
