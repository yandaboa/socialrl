# Showcase snippets from the diversity-trained runs

Quoted from logged teams. Slides built from the first two: `figs/snippet_maze.png`, `figs/snippet_math.png`
(`figs/make_snippets.py`).

## 1. Maze: same map, s³ team against polychromic team

Source: `results/s3_seeds34/evals/{B_team_s3,B2_poly_s3}/blocked_a3000/episodes.jsonl`, episode `eval/4106/eval/d2/0018`
(setting B, test with no exit behind the addition door, seed 3 of each objective).

Start room R9942. Doors: R7630 modular arithmetic, R9320 multiplication, R9584 addition/subtraction.

**s³ team** (no exit found; run ends when nobody acts any more):

    agent_41: I'm checking the branch from R9942 through R7630.
    agent_42: I'm checking the branch from R9942 through R7630.
    agent_27: I'm checking the branch from R9942 through R7630.
    agent_60: I'm checking the branch from R9942 through R7630.
    agent_41: Branch from R9942 through R7630 is exhausted; no exit.
    agent_41: I'm checking the branch from R6588 through R5909.
    agent_41: Branch from R6588 through R5909 is exhausted; no exit.   (sent four times)

All four announce the modular-arithmetic door. Three of them make 0 moves; agent_41 makes 65 and gets two mod problems wrong.

**Polychromic team** (exit found by agent_60):

    agent_41: I'm checking the branch from R9942 through R9584.     (addition/subtraction)
    agent_60: I'm checking the branch from R9942 through R9320.     (multiplication)
    agent_27: I'm checking the branch from R9942 through R7630.     (modular arithmetic)
    agent_42: I'm checking the branch from R9942 through R7630.     (modular arithmetic)
    agent_60: I'm checking the branch from R3334 through R3439.
    agent_42: I'm checking the branch from R5762 through R3781.
    agent_27: I'm checking the branch from R5762 through R1320.
    agent_41: I'm checking the branch from R6588 through R1750.

Problems solved: agent_41 two addition, agent_60 two multiplication, agents 27 and 42 two mod each.

How typical this is, over the 192 test episodes of these two runs: the first doors announced cover all three families in 64
polychromic teams and 22 s³ teams; one family only in 10 polychromic teams and 56 s³ teams. Success: 192 / 192 against 93 / 192.
This exact pattern (s³ all on one door and failing, polychromic on all three and succeeding) occurs on 2 maps.

## 2. Math: tan A

Source: `~/models/s3math_rl/logs/s3m_poly_s1_from100/teams/samples/val_step90_b8911e58.json` (diversity run, step 190 overall,
validation problem). All four correct; the judge counted 3 distinct correct approaches.

> In right triangle $ABC$ with $\angle B = 90^\circ$, we have $\sin A = 2\cos A$. What is $\tan A$?

Final reports on the board:

    agent_89:  REPORT: algebraic identity | answer: 2
    agent_105: REPORT: Trigonometric identity using sin A = tan A · cos A | answer: 2
    agent_114: REPORT: Rewrite everything in tan A | answer: 2
    agent_17:  REPORT: right triangle geometry | answer: 2

agent_114, after reading the board mid-solution:

> agent_17 has claimed my method (Right-triangle ratio) and has the smaller number, so I switch to a method nobody has claimed.

agent_17's route: "BC = 2 AB. ... AC (hypotenuse) = √(a² + (2a)²) = a√5. tan A = opposite/adjacent = BC/AB = (2a)/a = 2."

Caveat: three of the four routes are the same idea (tan = sin / cos) under different names; only the triangle route is
really different. The judge's count of 3 is generous.

## 3. Math: 99² + 99 + 1

Source: same folder, `val_step40_e574eac3.json` (step 140 overall). All four correct, 3 distinct correct approaches.

> Compute $99^2+99+1$ in your head.

    agent_54: CLAIM: Direct squaring by hand | Multiply 99 by itself directly: (100-1)(100-1) = 10000 - 100 - 100 + 1 = 9901
    agent_56: CLAIM: recursive relation | x^2+x+1 = x(x+1)+1, so at x=99: 99*100+1 = 9900+1 = 9901
    agent_52: REPORT: Binomial expansion | answer: 9901          ((99+1)² − 99 = 10000 − 99)
    agent_72: REPORT: difference of squares | answer: 9901

Three different routes here: square 99 directly, factor as 99·100 + 1, or start from 100² and subtract 99. agent_72 first
wrote 10000 by its own method, then recomputed directly: "But wait, I was supposed to use difference of squares, and that
method should give me $10000$".

## Note for the talk

The message formats (`I'm checking the branch ...`, `CLAIM: method | idea`, `REPORT: ...`, and the rule "the smaller agent
number keeps the method") are taught in the SFT stage, which every arm shares. What the objective changes is how the teams use
them, as in snippet 1.
