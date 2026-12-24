# Methods (draft)

<!--
Draft of Dec 8 2026, written from the code and run logs. Edit freely.

Open points to settle before this is final (each is also marked [TODO] in the text):
  1. Seeds, final step counts and which runs enter the paper: the flagship math runs (NEXT_BATCH.md) have not been run yet.
  2. Maze vs math diversity count: the maze runs count strategies COMPLETED WITH SUCCESS; the flagship math objective counts
     ALL approaches (the Poly-EPO count). Either rerun the maze with an all-strategies count or present the maze count as
     a variant.
  3. Maze runs used the standardised advantage; the flagship math runs use the mean-only advantage (standardised is an ablation).
  4. Name and citation of the independent judge used for the audit, and of the s³ paper and Poly-EPO.
  5. The exact message-delivery semantics of the harness (Section 1) should be checked against s3_rollout.py before submission.
  6. The additive objective (Section 2) has only been run in the maze, with any-success as its accuracy term and the count of
     strategies completed with success. It is implemented for math (`div_len`) but no math run has used it, and the variant
     with average success as the accuracy term has never been run. Decide whether to add a math run or present it as a
     maze-only comparison.
-->

## 1. Setting

We study cooperative teams of language-model agents that solve a problem while communicating through a shared message
board. A team consists of $n = 4$ agents that are copies of one policy $\pi_\theta$; agents differ only in their agent
number and in what they have read. We use the harness of s³ [TODO cite]: each agent works in its own context and has three
tools, `message` (post to the board), `read_messages` and `check_notifications`. Generation proceeds in pieces of 128 tokens,
so that the agents of a team advance in near-lockstep and a message posted by one agent can be read by the others while they
are still working [TODO verify delivery semantics]. Each agent has a token allowance $L_{\text{work}}$ for its work and a
further budget for its final answer; an agent that exhausts its allowance must answer.

For a problem $q$ a team produces a joint trajectory $\tau = (\tau_1, \dots, \tau_n)$. Agent $i$ receives an individual
outcome $r_i \in \{0, 1\}$ (a correct final answer in math, reaching an exit in the maze). All learning signals below are
functions of the team's outcomes, so every agent of a team receives the same reward.

## 2. Team objectives

All objectives have the form $f(\tau) = s(\tau) \cdot c(\tau)$: a team score $s$ times a token discount $c$ shared by every
objective.

**Token discount.** Following s³,

$$c(\tau) = 1 - \lambda \cdot \min\!\left(1, \frac{T(\tau)}{n L}\right), \qquad \lambda = 0.25,$$

where $T(\tau)$ is the number of tokens the team generated and $L$ the per-agent allowance (work plus final answer). A team
that fails scores zero and therefore pays nothing for length.

**Any-success (standard cooperative MARL; the s³ reward).**

$$s_{\text{any}}(\tau) = \max_i r_i .$$

**Average success.**

$$s_{\text{avg}}(\tau) = \frac{1}{n} \sum_{i=1}^{n} r_i .$$

This is the diversity objective below with its diversity factor removed, so the comparison between the two isolates that
factor.

We compare two ways of adding a diversity term to these, a product and a sum.

**Team polychromic objective (product; ours, the main method).** We apply the polychromic objective of Poly-EPO [TODO cite] to a team. Poly-EPO scores
a set of $n$ independent samples of one policy by the product of their mean reward and the diversity of the set; we score a
team of $n$ communicating agents the same way:

$$s_{\text{poly}}(\tau) = \left( \frac{1}{n} \sum_{i=1}^{n} r_i \right) \cdot \frac{D(\tau)}{n},$$

where $D(\tau) \in \{0, \dots, n\}$ is the number of distinct solution approaches among the team's $n$ solutions, as grouped by
a judge model (Section 5). As in Poly-EPO, an approach counts whether or not its answer is correct; only solutions the judge
marks as degenerate (no work on the problem) are excluded. A team with no correct agent scores zero however many approaches it tried, so diversity is never paid
for on its own. The weight of diversity relative to accuracy grows with the team's accuracy: on problems the team
rarely solves the objective is close to average success, and on problems it solves reliably it is dominated by the number
of approaches.

**Team additive diversity objective (sum).** The alternative adds the diversity term to the success term instead of
multiplying them:

$$s_{\text{sum}}(\tau) = (1 - \alpha) \max_i r_i + \alpha \, \frac{D_{\text{succ}}(\tau)}{D_{\max}}, \qquad \alpha = \tfrac12,$$

where $D_{\text{succ}}(\tau)$ is the number of distinct strategies that at least one agent of the team completed *with
success*, and $D_{\max} = \min(n, S)$ for a task with $S$ available strategies ($D_{\max} = n$ in math). This is the usual
way of combining a task reward with a diversity bonus. Its success term is the any-success reward, so with $\alpha = 0$ it is
standard cooperative MARL. [TODO: run so far only in the maze; see note 6 at the top.]

**How the two differ.** Both reward a team for covering more strategies, and with the success-conditioned count both give
zero to a team in which nobody succeeds. They differ in three ways:

- *Rate.* The sum pays the same amount for each further distinct strategy however many agents succeed. The product pays for
  diversity in proportion to the team's mean success, and for success in proportion to its diversity, so neither term can be
  raised while the other is zero.
- *Redundant success.* With any-success as its success term, the sum gives nothing for a second agent that succeeds by a
  strategy already covered; the product does, through the mean.
- *Unsuccessful diversity.* The product can use the all-approaches count $D$, as Poly-EPO does, because the mean-success
  factor still zeroes a failing team. The sum cannot: with $D$ in place of $D_{\text{succ}}$ a team would earn up to
  $\alpha$ for trying different approaches that all fail. We therefore use the sum only with $D_{\text{succ}}$.

To compare the two forms on equal terms we also run the product with the same success-conditioned count,
$s_{\text{poly}}^{\text{succ}} = \left(\tfrac1n \sum_i r_i\right) \cdot D_{\text{succ}} / D_{\max}$; the two objectives then
differ only in how the count is combined with success.

## 3. Advantage estimation and policy update

For each training problem we roll out $K = 8$ teams independently. A team's advantage is its objective relative to the
other teams of the same problem,

$$A_k = f(\tau^{(k)}) - \frac{1}{K} \sum_{j=1}^{K} f(\tau^{(j)}),$$

and is assigned to every generated token of every agent of team $k$. We do not divide by the per-problem standard deviation
(as in Dr. GRPO and Poly-EPO). With the division, a problem on which all teams score almost the same contributes as much
gradient as any other; in particular, when all teams succeed, differences in length alone are scaled up to full-size
advantages, which we found to drive the any-success baseline toward ever shorter outputs (Section [TODO ref]). We report the
standardised variant, $A_k / \operatorname{std}_j f(\tau^{(j)})$, as an ablation.

The policy is updated with the clipped PPO surrogate on these advantages, one epoch per batch, without a KL or entropy
term. Tool calls, messages and reasoning tokens are all part of the trajectory and are all trained.

**Relation to Poly-EPO.** Poly-EPO forms every size-$n$ subset of $N$ independent samples for a prompt, scores each subset,
and gives a sample the average advantage of the subsets that contain it; samples of one prompt therefore receive different
credit. In our setting the set is a team whose members interact, so teams cannot be recombined after the fact: each agent
belongs to exactly one team and the team is the unit of credit.

## 4. Dynamic sampling

A problem on which the team score before the token discount is identical for all $K$ teams carries no information about the
objective; its advantages come from length alone. Each step we therefore roll out $2B$ problems, discard those whose
pre-discount score $s$ is the same for all $K$ teams, and train on $B$ of the remainder (rolling out further problems if
fewer than $B$ remain). The test uses each arm's own score: for any-success it removes problems where all teams succeed or
all fail; for average success, problems where every team has the same number of correct agents; for the polychromic
objective, in practice only problems where every team fails; for the additive objective, problems where every team has the
same any-success outcome and the same count. Every arm rolls out the same number of problems and trains on the same number.
[TODO: dynamic sampling was introduced for the math runs; the maze runs did not use it.]

## 5. Approach judge

The diversity count $D$ is computed by a judge model that receives the problem and the full text of each of the $n$
agents' work and assigns each to a cluster of solutions that follow the same approach, with a reserved cluster for
degenerate responses. We use Poly-EPO's clustering rubric with additional rules for team transcripts: judge only the
mathematics actually carried out, ignore what an agent says about its teammates or its plans, do not treat restarts or
abandoned attempts as new approaches, and merge when in doubt. The judge is Qwen3-4B-Instruct-2507, served locally,
at temperature 0 with a constrained JSON output. If a judge call fails, the team is scored as a single cluster, so a judge
failure can never create reward.

Because the judge is small and is part of the reward, we audit it: evaluation transcripts are re-clustered by an independent,
larger judge [TODO name], and we report diversity under both. [TODO: one sentence on agreement once the final runs are
audited; in the first runs the training judge over-counted approaches relative to the audit, more so late in training.]

## 6. Warm start: supervised fine-tuning of a communication protocol

The base models do not use the message board productively on their own, so RL starts from a checkpoint that has been taught
a minimal coordination protocol by supervised fine-tuning (SFT), following s³.

**Math.** The protocol has two message templates, `CLAIM: <method> | <key idea>` and `REPORT: <method> | answer: <answer>`. An
agent lists two or three candidate methods, claims one, reads every notification, switches to an unclaimed method if a
teammate with a smaller agent number holds the same one, and reports its answer before its final boxed answer. The base
model follows this protocol from a prompt alone in about 1% of histories, so demonstrations are generated with guidance: a
script forces the protocol's tool calls and decision lines while the model writes the plan, the claims and all the
mathematics. We keep histories that reach a correct answer and follow the protocol, never selecting on the number of
distinct methods, and re-render them under a plain prompt that does not describe the protocol, so that the protocol has to be
learned. From 3,200 guided teams (12,800 agent histories) we keep 1,702 histories (1,637 for training) and fine-tune
Qwen3.5-4B-Base for 45 updates (AdamW, learning rate $10^{-5}$, 8 packs of 32,768 tokens per update). The resulting
checkpoint follows the protocol in 71% (held-out Polaris) and 86% (MATH-500) of histories at equal or slightly higher
accuracy than the base model, and is the common starting point of every RL arm.

**Maze.** As in s³, demonstrations come from a scripted team that explores depth-first, posts which door each explorer
takes and reports exhausted branches; Qwen3-1.7B is fine-tuned on them for 50 updates. [TODO: one sentence of results if
the maze is in the paper.]

## 7. Tasks

### 7.1 Mathematical reasoning

Problems come from Polaris-53K. We split it into 7,700 problems for SFT demonstrations, 300 held-out test problems and
45,291 RL training problems; the first 100 problems of MATH-500 serve as an easier validation set. An agent's outcome $r_i$
is whether its final boxed answer is correct. Agents have an allowance of 6,144 tokens for work, and the token discount uses
$L = 7{,}168$ (work plus final answer).

To report results by difficulty we label each held-out problem with the number of correct answers among four independent
base-model agents without communication, which gives strata of 108 (none correct), 96 (one or two) and 96 (three or four)
problems. The first stratum is our closest analogue to an out-of-distribution test in this task.

### 7.2 Maze exploration [TODO: keep if the maze results are in the paper]

A team of four explorers walks a tree-shaped maze; each explorer sees only its current room and the board. Training mazes
contain many exits and test mazes remove most of them, so that a team which has converged on one route fails out of
distribution. An explorer's outcome $r_i$ is whether it reaches an exit, and a "strategy" is an exit (setting A) or the
arithmetic family that gates a first-level branch (setting B: addition, modular arithmetic or multiplication, of increasing
difficulty). In setting A we train on mazes in which every dead end, or six of nine, is an exit and test with a single exit;
in setting B we test with the exits behind the easiest family removed. The maze has no judge: strategies are read from the
environment. Both diversity objectives are run here with the same count, distinct strategies *completed with success*
($D_{\text{succ}}$, with $D_{\max} = 3$ families in setting B), so the product and the sum differ only in form. [TODO: this holds
for setting B and for setting A with six of nine exits; the setting-A runs with every dead end an exit used an earlier count
for the product, distinct dead ends the team visited, and need a rerun or a footnote.] The maze
runs use the standardised advantage [TODO: reconcile with the math configuration, see the note at the top].

## 8. Training details

| | Math | Maze |
|---|---|---|
| Model | Qwen3.5-4B-Base, after SFT | Qwen3-1.7B, after SFT |
| Objectives compared | any-success, average success, product ($D$, all approaches) [TODO: sum] | any-success, average success, product and sum (both with $D_{\text{succ}}$) |
| Team size $n$ / teams per problem $K$ | 4 / 8 | 4 / 8 |
| Problems trained on per step $B$ | 8 (16 rolled out) | 8 |
| Gradient updates per step | 2 (4 problems each) | 2 |
| Steps | 200 [TODO confirm] | 75 (setting A), 50 (six of nine exits), 60 (setting B) |
| Optimiser | AdamW, learning rate $10^{-6}$, weight decay 0.01 | learning rate $4 \times 10^{-6}$ |
| PPO clipping | ratio in $[0.8, 1.28]$, dual clip 3 | [TODO] |
| Gradient clipping | 0.3 | [TODO] |
| Sampling | temperature 1.0, no top-$p$ / top-$k$ truncation | [TODO] |
| Work allowance per agent | 6,144 tokens, pieces of 128 | 3,000 tokens (setting B) [TODO setting A] |
| Token discount $\lambda$ | 0.25 | 0.25 |
| Judge | Qwen3-4B-Instruct-2507 | none (strategies are read from the environment) |
| Seeds | [TODO] | 2 per arm [TODO update] |

All arms of a comparison start from the same SFT checkpoint, are offered the same problems in the same order (which of
them are kept depends on the arm's filter, Section 4), and differ only in the team score $s$ (and, for the ablation, in the standardisation of the advantage). Training uses verl with vLLM rollouts.

## 9. Evaluation

Every [TODO 20] steps and before training we evaluate the current policy with one team per problem, sampled at temperature
1.0 under the training prompt, on the MATH-500 validation problems and on all 300 held-out Polaris problems. We report:

- **Team success:** the share of teams with at least one correct agent.
- **Agent accuracy:** the mean of $r_i$ over agents.
- **Approach diversity of correct solutions:** the number of distinct approaches among a team's correct agents, averaged
  over teams with at least one correct agent, and the share of teams with two or more distinct correct approaches. We
  evaluate diversity on correct solutions for every arm, including the arm whose reward counts all approaches, because the
  quantity of interest is how many different ways a team can solve a problem.
- **Communication:** messages sent and messages read per agent.
- **Cost:** tokens generated per agent.

Differences between arms are computed per problem (the same problems are evaluated in every arm) and pooled over the
evaluations of the second half of training; we report the paired standard error. This error reflects evaluation noise only,
not variation between training seeds [TODO: seeds].

For the maze, the test is out of distribution by construction (Section 7.2) and we report team success on [TODO 192] test
episodes per checkpoint, together with which strategies each explorer completes.
