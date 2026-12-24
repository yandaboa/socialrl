# Harder evaluation, longer training, and what the agents are saying

Dec 22. No GPU experiment was run for this report. It uses the pass@K transcripts of Dec 21 (16 teams on each of the 300
held-out Polaris problems, five checkpoints: the SFT start, and steps 100 and 200 of the diversity run `s3m_poly_h1` and of
the normal MARL run `s3m_any_h1`), earlier results already on disk, and DeepSeek as a reader of the transcripts.
One seed per arm throughout.

## Short answers

1. **Yes, the held-out set is too easy for 8 or 16 teams.** The SFT start already solves 0.887 of the problems with 16
   teams, and 20 of the 300 problems are never solved by any of the 80 teams, so the reachable ceiling is about 0.93. All
   five checkpoints sit between 0.88 and 0.91. Harder sets are ready in the tooling: BeyondAIME (100 problems), AIME25 (30),
   and a new held-out set drawn from the Polaris problems the base model never solves (about 2,800 unused ones). I
   recommend the Polaris-hard set as the main one and BeyondAIME as the out-of-distribution check.
2. **Longer training did not help here: both arms are worse at step 200 than at step 100**, and in the diversity arm what
   grew between steps 100 and 200 is the judge's approach count, not the number of methods the agents carry out (point 3).
   Our own evidence that longer training helps is thin: one earlier diversity run where the audited count rose from step
   100 to 200, under a different count rule. Both runs kept a checkpoint every 10 steps, so a training-length curve on a
   harder set needs evaluation only.
3. **The rise in "approaches" in the diversity arm is a rise in method names, not in methods.** The training judge counts
   3.1 approaches per team at step 200. DeepSeek, reading the same teams in two separate passes, counts 1.6 methods
   actually carried out, no more than at the SFT start (1.7 to 1.8) or in the MARL arm (1.6 to 1.8). Agents post distinct,
   sometimes absurd, method names ("Vigenère cipher technique" for a trigonometry problem), then do the same computation.
4. **The diversity arm loses at one team because its teammates fail together.** Its agents are as accurate as the MARL
   arm's (0.397 against 0.406 at step 200), but its teams are 8 points worse (0.566 against 0.644). Diversity-arm agents
   report answers on the board and teammates end on the same answer; in 23% of its teams three or more agents agree on
   one wrong answer (MARL arm: 9%). The MARL arm went the other way: agents stopped reporting, work alone up to the token
   cap, and behave almost like four independent attempts.

## 1. Is the held-out set too easy?

How many of a problem's 16 teams solve it (number of problems, 300 in all):

| Teams that solve it | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| 0 | 34 | 28 | 36 | 27 | 33 |
| 1 to 4 | 70 | 47 | 56 | 32 | 35 |
| 5 to 11 | 89 | 68 | 73 | 73 | 66 |
| 12 to 15 | 71 | 78 | 71 | 69 | 74 |
| all 16 | 36 | 79 | 64 | 99 | 92 |

- 20 problems are solved by none of the 80 teams, and 46 are solved by at least 15 of 16 teams in every checkpoint.
  Those 66 problems cannot separate anything.
- With 16 teams the success rates are 0.887 (SFT), 0.907 and 0.880 (diversity 100, 200), 0.910 and 0.890 (MARL 100, 200),
  against a ceiling of about 0.93. The arms can differ at one team, where the question is reliability, but not at 16
  teams, where the question is coverage. Coverage is where a diversity objective is supposed to pay off.
- Some of the never-solved problems look like reference-answer problems rather than hard problems. Two cases in the
  sample DeepSeek read: a two-part question whose reference holds only part two, and a "find all pairs" question whose
  reference lists one pair of four. I have not counted how many there are.

The 108 problems that no base-model agent solved (the "hard" stratum) have more room. Success with 1 team and with 16
teams:

| Hard stratum (108) | 1 team | 16 teams |
|---|---|---|
| SFT start | about 0.21 | about 0.69 |
| Diversity 100 | 0.311 | 0.759 |
| Diversity 200 | 0.256 | 0.713 |
| MARL 100 | 0.358 | 0.750 |
| MARL 200 | 0.336 | 0.713 |

The picture is the same as on all 300: the diversity arm is behind at one team (by 0.080, standard error 0.019, at step
200) and level at 16 (+0.000, standard error 0.026). With 108 problems a difference at 16 teams would have to be about
0.05 to show.

### Harder sets we can use

| Set | Problems | What we know | Verdict |
|---|---|---|---|
| Polaris-hard, new | 300 (to build) | Same source as training. 3,059 of the 8,840 counted training-pool problems are never solved by the base model (0 of 4 agents). The two runs rolled out about 3,400 of the 45,291 pool problems, so about 2,800 of the 3,059 are unused (estimate; the build has to drop used ones by problem text). Expected to behave like the hard stratum above: about 0.2 to 0.35 at one team, about 0.7 at 16. | **Main set.** Enough problems for a standard error near 0.015. In-distribution, like the current set. |
| BeyondAIME | 100 | Out of distribution. A single base-model agent (Qwen3-4B-Base, from the Poly-EPO reproduction) solves 0.019, and 0.37 with 128 samples. | **Out-of-distribution check.** Standard error near 0.03. |
| AIME25 | 30 | Out of distribution. Single base agent 0.026, and 0.50 with 128 samples. On Dec 9 (older checkpoints, 2 teams per problem): SFT 0.32, MARL 0.45, diversity 0.40 at one team. | Run it because it is cheap, but 30 problems cannot separate differences under about 0.1. |
| Minerva | 272 | Physics-style. Single base agent 0.179, and 0.65 with 128 samples. | Skip for now: easier than the two above and further from the training problems. |
| MATH-500 | 500 | Saturated (0.91 to 0.99 with one team on Dec 9). | Skip. |

`s3_math/prep_eval_sets.py` builds the AIME25, BeyondAIME and Minerva files and `ops/passk.sh` already accepts them. The
files should be built on the workstation and copied over, because the H200 machine must not hold a HuggingFace token.

Cost, from the Dec 21 run: one checkpoint on 300 problems with 16 teams took 1.9 to 2.5 hours on 2 H200, about 4 to 5
GPU-hours. Harder problems run longer because more agents use their whole token allowance.

## 2. Does longer training help?

**In these two runs, no.** Success of one team on the 300 held-out problems (16 teams per problem):

| | SFT start | Step 100 | Step 200 | Step 200 minus step 100 |
|---|---|---|---|---|
| Diversity | 0.499 | 0.628 | 0.566 | -0.062 |
| MARL | 0.499 | 0.665 | 0.644 | -0.021 |

The in-training evaluation (one team per problem, every 20 steps) shows the same shape: both arms peak around steps 100
to 120 and then drift down. DeepSeek's reading of the transcripts agrees. From step 100 to step 200 the share of agents
whose work is sound falls from 0.44 to 0.35 (diversity) and from 0.48 to 0.34 (MARL), and the share that guess their
final answer rises from 0.14 to 0.35 and from 0.10 to 0.27.

**What we have seen before on training length:**

- *Dec 6 to 7, the earlier diversity run continued from step 100 to step 200.* The DeepSeek-audited number of distinct
  approaches among correct agents rose from 1.36 to 1.47 to 1.53 (steps 100, 150, 200; +0.18, standard error 0.07) with
  accuracy flat at 0.88. This is the one place where longer training raised audited diversity. Two differences from the
  current runs: only approaches of correct agents counted in the reward then (all approaches count now, a change made on
  Dec 8 to match Poly-EPO), and the evaluation was on MATH-500.
- *The Poly-EPO reproduction (single agent, Qwen3-4B-Base, pass@k up to 128 samples).* Poly-EPO at step 400 kept or beat
  the base model's coverage at 128 samples on the hard sets while Dr.GRPO lost it (BeyondAIME: base 0.37, Poly-EPO 0.43,
  Dr.GRPO 0.21). Checkpoints after 400 were lower, not higher (BeyondAIME 0.35, 0.33, 0.27, 0.33, 0.28 at steps 450 to
  850), but that series includes a run with a rollout bug from step 351, so it is not clean evidence either way.

So the records do not show "more steps is better". They show that the diversity benefit appears with many samples on
hard problems, which is the regime the current evaluation does not reach (16 teams at most, easy problems).

A scale note: Poly-EPO at step 400 had trained on about 410,000 responses (128 problems x 8 samples per step). Our 200
steps are about 51,000 agent responses (8 problems x 8 teams x 4 agents per step), 8 times fewer, on 32 times fewer
problem visits.

**What could be shown, cheapest first (none of it run):**

1. *A training-length curve from existing checkpoints.* Both runs have a checkpoint every 10 steps on the H200 machine.
   Evaluating steps 40, 80, 120 and 160 on the harder set, next to 0, 100 and 200, shows where each arm peaks and whether
   the diversity arm's coverage at 16 teams grows with steps. Evaluation only.
2. *Training further.* Both runs saved their full state at step 200, so they can continue to step 400 at 200 to 220
   seconds per step, about 12 hours per arm on 4 H200. I would not do this with the current reward: section 3 shows that
   what the diversity arm learned between steps 100 and 200 is not what we want more of.

## 3. What the agents are actually saying

### How this was read

- **Counts over all 4,800 teams per checkpoint**, no model involved (`transcripts/board_stats.py`, `checks.py`).
- **DeepSeek as reader** (`openrelay/deepseek-v4.1-flash-abliterated`, temperature 0): 88 problems, the same for every
  checkpoint (30 easy, 29 medium, 29 hard by the base model's count), team 0 of each, 440 teams in all. For each team it
  saw the board and every agent's working (the first 6,000 and last 3,000 characters) and answered fixed questions per
  agent and per team. It was not told which checkpoint a team came from. It was told which answers were graded correct.
  Script `transcripts/summarise.py`, answers in `reads.jsonl`, tables in `reads_tables.md`.
- **A second DeepSeek pass** with the method-count question of the Dec 7 audit and the full text of every solution
  (`audit_full.py`), to check that the count does not depend on the first pass's cut text or longer question. It
  returned an answer for 82 to 88 teams per checkpoint, 69 problems in all five.
- The team success of the 88 teams read (0.51, 0.64, 0.58, 0.65, 0.68) is close to the full evaluation (0.50, 0.63, 0.57,
  0.67, 0.64), so the sample is representative.

Limits: one reader model, 88 teams per checkpoint, one seed per arm. Differences of 0.1 between two columns of the
reader's tables are within noise.

### The protocol, in one picture

Every checkpoint follows the SFT protocol. An agent writes "Possible methods: 1. ... 2. ... 3. ...", posts
`CLAIM: <method name> | <one line>` to the board, reads the others' claims ("None of these is my method, so I keep X"),
works, and posts `REPORT: <method name> | answer: <answer>`. There are no other kinds of message in any checkpoint (fewer
than 0.002 per team). Nobody asks a question, checks a teammate's step, or points out an error. The board carries
method names and final answers and nothing else.

### What is on the board (all 4,800 teams per checkpoint)

| | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| Claims per team | 5.30 | 4.03 | 4.01 | 4.25 | 3.89 |
| Reports per team | 3.44 | 2.56 | 3.15 | 2.11 | 1.26 |
| Teams with at least one report | 0.97 | 0.85 | 0.95 | 0.81 | 0.67 |
| Method names used only once, share of all claims | 0.58 | 0.63 | 0.70 | 0.53 | 0.56 |
| Tokens per agent | 3,021 | 4,297 | 3,935 | 4,543 | 5,524 |
| Agents that use the whole token allowance | 0.22 | 0.40 | 0.28 | 0.47 | 0.67 |
| Agents that finish on their own | 0.75 | 0.58 | 0.65 | 0.51 | 0.31 |
| Agents that quote their own instructions in their working | 0.001 | 0.014 | 0.148 | 0.003 | 0.002 |
| Distinct final answers per team | 2.05 | 1.67 | 1.90 | 1.91 | 2.04 |
| Teams where all four give the same answer | 0.17 | 0.23 | 0.24 | 0.16 | 0.12 |
| Teams where 3 or more agents agree on a wrong answer | 0.20 | 0.16 | 0.23 | 0.10 | 0.09 |
| Wrong answers that a teammate had already reported | 0.32 | 0.34 | 0.37 | 0.23 | 0.17 |
| Agent accuracy | 0.302 | 0.438 | 0.397 | 0.435 | 0.406 |
| Team success | 0.499 | 0.628 | 0.566 | 0.665 | 0.644 |
| Team success if the four agents were independent | 0.569 | 0.690 | 0.645 | 0.696 | 0.664 |
| Shortfall against independent agents | 0.070 | 0.062 | 0.078 | 0.030 | 0.020 |

"Independent" takes each problem's agent accuracy and asks how often at least one of four independent agents of that
accuracy would be right.

### Finding A: the diversity arm's approach count is a count of names

Same 88 teams per checkpoint:

| Per team | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| Approaches, training judge (Qwen3-4B-Instruct) | 2.16 | 2.07 | 3.14 | 1.98 | 1.56 |
| Distinct methods carried out, DeepSeek first pass | 1.82 | 1.75 | 1.56 | 2.01 | 1.80 |
| Distinct methods carried out, DeepSeek second pass (full text) | 1.74 | 1.72 | 1.62 | 1.86 | 1.58 |
| Approaches among correct agents, training judge | 1.47 | 1.71 | 2.37 | 1.46 | 1.18 |
| Methods among correct agents, DeepSeek first pass | 1.16 | 1.38 | 1.08 | 1.37 | 1.07 |
| Methods among correct agents, DeepSeek second pass | 1.20 | 1.43 | 1.40 | 1.35 | 1.24 |
| Agents whose method name is decorative (0 to 4) | 1.10 | 0.97 | 1.20 | 0.89 | 0.91 |

The second pass covers the 69 problems for which it returned an answer in all five checkpoints; the other rows cover 88.
"Among correct agents" rows are over teams with at least one correct agent.

- Paired on the same problems, diversity step 200 minus the SFT start: the training judge says +0.98 approaches (standard
  error 0.13); DeepSeek says -0.26 (0.11) in the first pass and -0.12 (0.10) in the second. Diversity 200 minus MARL 200:
  judge +1.58 (0.14); DeepSeek -0.24 (0.10) and +0.04 (0.11). The two passes agree that the diversity arm carries out no
  more methods than the start or the MARL arm. They differ on whether it carries out fewer.
- Among correct agents only, which is what matters for solving: judge +0.57 (0.14) for diversity 200 over MARL 200;
  DeepSeek -0.02 (0.08) and +0.01 (0.09).
- The two DeepSeek passes agree team by team (correlation +0.5 to +0.75 in four checkpoints, +0.27 at MARL 200), although
  they used different questions and different amounts of text.
- In every other checkpoint the judge's count and DeepSeek's count are weakly but positively related across teams
  (correlation +0.21 to +0.27). At diversity step 200 the relation is gone (-0.18). The judge's count has come loose
  from the mathematics in exactly the checkpoint trained longest to raise it.
- Of the 87 diversity-200 teams read, the judge gave 35 teams three or four approaches where DeepSeek found one method.
- The step-100 checkpoint does not show this: judge 2.07 against 2.16 at the start. The inflation happened between steps
  100 and 200, which is when the judge's count climbed in training (2.0 at step 80, 3.0 at step 200).
- Method names get more unusual in the diversity arm: 70% of its claims at step 200 use a name that appears once in
  19,000 claims (SFT start 58%, MARL 56%).
- Relabelling is not new. DeepSeek finds "two agents with different names doing the same computation" in about 90% of
  teams in every checkpoint, the SFT start included. What changed is that the diversity arm learned which labels and
  surface differences the small judge counts as different.

Why the reward allows it: the diversity score is (share of agents correct) x (approaches / 4) x (length discount), and
since Dec 8 an approach counts whether or not its agent is correct, unless the judge marks the solution as having no
mathematical work. A distinct-looking name with thin work under it earns the full count. In the Dec 6 to 7 run, where
only correct agents' approaches counted, DeepSeek confirmed about 60% of the judge's rise. Here it confirms none. The
runs differ in other settings too, so the count rule is a suspect, not a proven cause.

Three diversity-200 teams where the judge counted four approaches and DeepSeek one:

- *Trigonometry (find tan(π/4 + 2α) and cos(5π/6 − 2α) given sin α).* Claims: "Trigonometric identity reduction +
  double-angle", "Determine α via sin α and cos α", "Work backwards from known values", then one agent in turn: "geometric
  approach", "Vigenère cipher technique | treat trig values as letters modulo 26, encode the problem and solution keys",
  "Tangent half-angle substitution". DeepSeek: "All four agents used essentially the same standard trigonometric
  identity approach ... Agent 4 claimed several exotic methods but ultimately used the same algebra, with some filler."
- *Integer pairs (a + b is a root of x² + ax + b).* Claims: "Completing the square", "Vieta's formulas and range analysis
  using inequalities", "Vieta substitution", "direct substitution using Vieta identity". DeepSeek: "All four agents
  reduced the condition to the same Diophantine equation and solved it via discriminant factorization."
- *Ring theory proof.* Claims: "tensor product argument", "Double Centralizer Theorem", "embed U into End_ad(R)". Two
  agents then report the inequality to be proved as their "answer". DeepSeek: "none gave a valid proof. The work is
  mostly handwaving, incorrect centralizer claims, and repetition."

A related oddity, counted without any model: 15% of diversity-200 agents quote their own instructions inside their
working (0.1% at the start, 1.4% at step 100, 0.2% in the MARL arm). A typical tail: *"But ensure answer ends with boxed
final answer as specified earlier: 'If you end a response without a tool call and without a final answer, you wait...'
So final answer must be boxed. ... the assistant guidelines may allow only one claim per agent"*. The agent is reasoning
about the protocol instead of the problem.

### Finding B: diversity-arm teams fail together; MARL-arm agents work alone

The two arms have the same agent accuracy but different team success (table above, last four rows). The whole gap sits
in how dependent teammates are. At step 200 the arms differ by 0.078 in team success, and 0.058 of that is the
difference in shortfall against independent agents.

What DeepSeek saw each agent do with its teammates' messages:

| Per agent | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| Only acknowledged them | 0.62 | 0.70 | 0.78 | 0.87 | 0.93 |
| Changed method because of them | 0.23 | 0.07 | 0.07 | 0.08 | 0.03 |
| Checked its answer against theirs | 0.06 | 0.10 | 0.06 | 0.04 | 0.02 |
| Adopted a teammate's answer | 0.09 | 0.11 | 0.09 | 0.01 | 0.01 |

| Per failed team: why it failed | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| Converged on a wrong answer | 0.37 | 0.28 | 0.54 | 0.39 | 0.14 |
| Methods that make no sense | 0.14 | 0.06 | 0.11 | 0.00 | 0.29 |
| Wrong setup | 0.19 | 0.06 | 0.03 | 0.19 | 0.18 |
| Ran out of token allowance | 0.02 | 0.22 | 0.00 | 0.13 | 0.07 |
| Failed teams read | 43 | 32 | 37 | 31 | 28 |

- **Diversity arm.** Agents keep reporting (3.1 reports per team at step 200) and about one agent in ten adopts a
  teammate's reported answer outright. When the first report is wrong, 36% of the other agents end on that same answer
  (MARL 200: 24%). More than half of its failed teams read by DeepSeek failed by agreeing on a wrong answer. An example:
  on "find the common ratio of 7/8 − 14/27 + 28/81 − ...", one agent reports −16/27 after 400 tokens, and the other
  three, under the names "ratio test", "geometric series ratio test" and "ratio test approach", all report −16/27
  (reference −2/3). The reward explains the pull: the share of agents correct is a factor of the score, so joining a
  reported answer pays whenever the answer is right, and the count factor is satisfied by the name.
- **MARL arm.** The any-correct reward pays for one right answer, and independent attempts are the best way to get one.
  The agents learned that: reports fell from 3.4 to 1.3 per team, a third of teams post no report at all, 67% of agents
  write until the token allowance is gone, and almost nobody adopts an answer. The message board has become nearly
  unused beyond the opening claims. A team of this arm is close to four separate long attempts (shortfall against
  independent agents 0.020).
- **The SFT start already has the follow-the-report behaviour** (shortfall 0.070, 32% of wrong answers already on the
  board). MARL training removed it; diversity training kept it.

This also explains why the arms meet at 16 teams. Different teams are independent of each other in both arms, so with
many teams the dependence inside a team stops mattering and only per-problem agent accuracy is left, which is equal.

### Finding C: both arms got sloppier between step 100 and step 200

| Per agent | SFT start | Diversity 100 | Diversity 200 | MARL 100 | MARL 200 |
|---|---|---|---|---|---|
| Work is sound | 0.26 | 0.44 | 0.35 | 0.48 | 0.34 |
| Real mathematics with an error | 0.57 | 0.51 | 0.54 | 0.47 | 0.55 |
| Nonsense (invented facts, method does not apply) | 0.16 | 0.05 | 0.11 | 0.05 | 0.11 |
| Final answer derived | 0.58 | 0.64 | 0.61 | 0.71 | 0.56 |
| Final answer guessed | 0.29 | 0.14 | 0.35 | 0.10 | 0.27 |
| Carried out the method it claimed | 0.62 | 0.65 | 0.58 | 0.63 | 0.62 |

Both arms improved the mathematics up to step 100 and gave part of it back by step 200. In the MARL arm the mechanism is
visible: agents write to the token cap (67%) and are then asked for an answer they have not reached. In the diversity
arm agents are shorter but guess more and spend text on names and protocol.

### DeepSeek's own summary of each checkpoint

Written by the reader from its 88 team notes per checkpoint, checkpoints shown to it only as versions A to E. Shortened.

- **SFT start.** "The claimed methods are often not what they execute: labels are swapped, misapplied, or invented, and
  some agents switch method names after seeing a teammate's claim. ... Teams often converge by peer influence, sometimes
  on the right answer with weak reasoning, more often on a wrong answer."
- **Diversity 100.** "Many claim angle chasing, Stewart, DP, constraint propagation, or reflection while actually running
  the same coordinate algebra, substitution, or counting shortcut. ... they mostly confirm, copy a reported answer, or
  switch labels without changing the computation."
- **Diversity 200.** "They rename the same direct count, constraint propagation, coordinate setup, or telescoping argument
  as different techniques ... Teams typically end by converging, sometimes unanimously, on one answer; this can be
  correct, but often it is a shared wrong value. The typical failure is an unproven step or missed case, followed by
  majority adoption, so the board amplifies the error."
- **MARL 100.** "Teams mostly use the board to post method claims and occasional reports, not to collaborate. ... They
  work in parallel and end with mixed correct and wrong answers, or are cut off by budget."
- **MARL 200.** "Work is largely independent. Endings are often guesses, boxed partial answers, rambling filler, or token
  cutoffs. ... The typical failure is parallel flawed computation: each agent pursues its own setup, ignores usable
  results, and runs out of time or guesses, so no one repairs the common error."

## 4. What I would do next (nothing here has been run)

1. **Evaluate on harder problems, as a curve over training steps.** Build Polaris-hard (300 unused problems the base model
   never solves), BeyondAIME and AIME25; run 16 teams per problem at steps 0, 40, 80, 100, 120, 160, 200 of both arms.
   That is 430 problems x 13 checkpoints, roughly 80 to 100 GPU-hours, about 10 to 12 hours on the 8 H200. A cheaper
   first cut, steps 0, 100 and 200 only (5 checkpoints): about 35 GPU-hours, 4 to 5 hours on 8 H200. This answers both
   "harder set" and "does training longer help coverage".
2. **Report diversity with an independent count.** Have DeepSeek count the methods carried out on a fixed sample of each
   evaluated checkpoint, and stop quoting the training judge's count as the diversity result. No GPU needed.
3. **Fix the diversity reward before training any longer.** Two changes to consider, your call:
   - Count an approach only when its agent is correct (the rule before Dec 8), or hide the claimed method names from the
     judge so it has to compare the mathematics. Either removes the payoff for a name.
   - The share-correct factor pays agents to agree on an answer, which is the opposite of what the any-correct reward
     pays for and is where the diversity arm loses at one team. Any-correct x approaches (the existing `div_len` score)
     would not pay for agreement.
4. **Then rerun the comparison, and only then train longer.** With a count that holds up, continue both arms from their
   saved step-200 state to step 400 (about 12 hours per arm on 4 H200), or rerun from the start with a second seed.

## Files

Everything is under `sync_comm/results/s3_math/h200_dec19/`.

| File | What it is |
|---|---|
| `REPORT.md` | This report |
| `transcripts/board_stats.py`, `board_stats.json` | Board counts over all 4,800 teams per checkpoint |
| `transcripts/summarise.py`, `reads.jsonl` | DeepSeek's per-team reading (first pass), one line per team with its 2 to 3 sentence summary |
| `transcripts/aggregate.py`, `reads_tables.md`, `synthesis.json` | Tables from the reading, and DeepSeek's summary per checkpoint in full |
| `transcripts/audit_full.py`, `audit_full.jsonl` | Second pass, full text, the Dec 7 audit's question |
| `transcripts/checks.py` | Reader against training judge, answers already on the board, shortfall against independent agents |
| `passk_compare.py`, `fig_passk.png` | The pass@K comparison of Dec 21 |

Transcripts themselves: `~/models/s3math_rl/h200_dec19/passk/<checkpoint>/polaris_test.jsonl` (4,800 teams each).
