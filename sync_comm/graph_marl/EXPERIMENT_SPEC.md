# Experiment Specification: Diverse Multi-Agent RL for OOD Generalization

## 1. Research Hypothesis

Standard cooperative multi-agent RL optimizes collective performance on the training distribution. When multiple strategies achieve the same reward, agents may converge toward a subset of easily discovered strategies, neglecting alternative approaches.

We hypothesize that explicitly encouraging diversity among successful trajectories during training improves collective generalization under distribution shift, even when diversity provides little or no benefit to training task success.

We investigate this through two procedurally generated environments inspired by the graph exploration setting in the $s^3$ paper.

## 2. Shared Environment and Agent Harness

### Environment

- Tree-structured graph with branching factor $B$ and depth $H$.
- Corridors of length $L$ connect successive junctions.
- Randomized room identifiers generated independently for each episode.
- Each agent starts at the root and explores its own copy of the same environment.
- Agents share the same graph topology, exit locations, and room challenges.
- Agents have limited action and token budgets.
- All agents finish their rollouts, even if another agent has already succeeded.

### Agent Tools

| Tool | Description |
|---|---|
| `look()` | Observe the current room and adjacent rooms. |
| `move(room_id)` | Move to an adjacent room. |
| `submit_answer(answer)` | Submit an answer to the current room's challenge (math environment only). |
| `message(agent_id, text)` | Send a message to another agent or broadcast. |
| `read_messages()` | Retrieve incoming messages. |

Communication should be configurable and disabled for initial experiments.

### Initial Configuration

| Parameter | Default |
|---|---|
| Base model | Qwen3-1.7B |
| Number of agents | 4 |
| Branching factor | 3 |
| Tree depth | 2 |
| Terminal rooms | 9 |
| Corridor length | 3 |
| Policy sharing | Shared initially |
| RL algorithm | Team-relative GRPO |
| Communication | Disabled initially |

The action budget should initially allow an agent to reach one terminal room, but not return to the root and explore a second complete path. This makes collective exploration coverage consequential.

## 3. Experiment A: Vanilla Graph Exploration

### Environment

Agents navigate a tree in search of valid exits. A configurable subset of terminal rooms are designated as exits.

Define exit density as

\[
\rho = \frac{E}{B^H},
\]

where $E$ is the number of valid exits.

An agent receives a binary reward of 1 if it reaches a valid exit within its budget, and 0 otherwise.

### Training Distribution

Train separate populations at different exit densities:

- Sparse: 1/9
- Medium: 3/9
- Dense: 6/9
- Fully dense: 9/9

Exit locations are sampled uniformly without replacement at the beginning of each episode. Agents cannot identify whether a terminal room is an exit before reaching it.

The sparse setting naturally incentivizes diverse exploration. As exit density increases, the marginal benefit of diversity under standard team reward decreases. In the fully dense setting, all successfully traversed paths are equally rewarding.

### Evaluation Distribution

Evaluate every trained population on the same held-out environments:

- **ID:** Fresh graphs with the training exit density.
- **OOD-Sparse:** Exactly one valid exit, uniformly sampled.
- **OOD-Depth:** Increased graph depth, with a proportionally adjusted navigation budget.
- **OOD-Topology:** Unseen branching factors or irregular tree structures.

OOD-Sparse is the primary evaluation. The remaining settings are secondary evaluations of structural generalization.

### Hypothesis

Standard MARL will exhibit weaker incentives for coordinated exploration as training exit density increases. Diversity-aware MARL should maintain broader exploration coverage and consequently achieve higher success rates in sparse-exit evaluation environments.

## 4. Experiment B: Math-Gated Graph Exploration

### Environment

Extend the vanilla environment by introducing procedurally generated mathematical challenges at rooms along each path.

An agent must correctly solve a room's challenge before proceeding deeper into the graph. Incorrect answers consume part of the action budget, and agents receive no intermediate task reward for correct answers.

Different root branches correspond to different mathematical problem families and difficulty levels.

| Branch | Problem family | Example |
|---|---|---|
| A | Addition and subtraction | 137 + 285 |
| B | Multiplication | 37 × 46 |
| C | Modular arithmetic | 137² mod 11 |

Each path contains multiple challenges of its corresponding family. Problems are generated independently each episode, with exact programmatic verification.

All paths have identical lengths, action budgets, and terminal rewards.

### Difficulty Calibration

Before RL training, evaluate the pretrained model's ability to solve each problem family.

Adjust operand ranges and problem complexity to achieve approximately:

| Branch | Initial path completion rate |
|---|---|
| Easy | 70–90% |
| Medium | 30–60% |
| Hard | 10–30% |

These are calibration targets rather than assumed model capabilities. Hard branches must remain learnable; otherwise, diversity incentives may encourage unsuccessful exploration without producing useful competencies.

Randomize the mapping between mathematical problem families and room identifiers across episodes. Agents should be able to observe which problem family a root branch contains before committing to it.

### Training Distribution

Initially, every terminal room is a valid exit.

Standard MARL can therefore maximize training success by consistently selecting the easiest mathematical branch. There is no requirement to acquire the mathematical competencies necessary to traverse harder branches.

Diversity-aware MARL instead receives an incentive to successfully complete different branches, encouraging the population to develop a broader set of capabilities.

Once the initial experiment is established, repeat the exit-density sweep from Experiment A.

### Evaluation Distribution

- **ID:** All exits available, with fresh mathematical problems.
- **OOD-Easy-Blocked:** All exits belonging to the easiest problem family are disabled.
- **OOD-Sparse:** Only one uniformly sampled terminal room is a valid exit.
- **OOD-Difficulty:** Mathematical problems use held-out operand ranges or increased complexity.
- **OOD-Compositional:** Paths contain previously unseen combinations of mathematical problem families.

Exit availability is hidden until the agent reaches the terminal room.

### Capability Evaluation

Separately evaluate each trained policy on each mathematical problem family, both as standalone questions and through forced-branch navigation.

This distinguishes three possible sources of improvement:

1. Better selection of diverse branches.
2. Better mathematical problem-solving capabilities.
3. Better coordination between complementary agents.

### Hypothesis

Standard MARL will preferentially exploit easier mathematical branches and acquire fewer alternative capabilities. Diversity-aware MARL will learn a broader set of mathematical competencies, improving collective performance when previously reliable strategies become unavailable.

## 5. Training Objectives

Let $N$ denote the number of agents, $\tau_i$ the trajectory of agent $i$, and $R_i$ its binary terminal success.

### Baseline A: Individual Reward Maximization

\[
J_{\mathrm{ind}} =
\mathbb{E}\left[\frac{1}{N}\sum_{i=1}^{N}R_i\right].
\]

Agents optimize their individual probability of success without explicit incentives for population diversity.

### Baseline B: Standard Cooperative MARL

\[
J_{\mathrm{team}} =
\mathbb{E}\left[\max_i R_i\right].
\]

The team succeeds if at least one agent succeeds.

This is equivalent to collective pass@$N$ and closely resembles the task-success component of the $s^3$ exploration objective.

### Baseline C: Polychromic MARL

\[
J_{\mathrm{poly}} =
\mathbb{E}\left[
\frac{1}{N}\sum_i R_i
\cdot D(\tau_1,\ldots,\tau_N)
\right].
\]

Here, $D$ measures behavioral diversity across the population.

Initially, use normalized unique terminal-room coverage or root-branch coverage. Later, investigate more general trajectory-based diversity metrics.

### Proposed Method: Successful Strategy Coverage

Let $b_i$ denote the strategy selected by agent $i$, and let $S$ denote the number of available strategies.

\[
C(\boldsymbol{\tau}) =
\frac{1}{\min(N,S)}
\sum_{b=1}^{S}
\max_i
\left(R_i\mathbf{1}[b_i=b]\right).
\]

This measures the number of distinct strategies successfully completed by the population.

The proposed objective is

\[
J_{\mathrm{div}} =
\mathbb{E}\left[
(1-\lambda)\max_i R_i
+\lambda C(\boldsymbol{\tau})
\right].
\]

The coefficient $\lambda$ controls the trade-off between immediate collective success and successful strategy diversity.

For the vanilla environment, strategies correspond to terminal rooms or root branches. For the math environment, strategies correspond to mathematical problem families.

Unlike an unconditional diversity bonus, this objective does not reward agents simply for visiting different branches and failing.

## 6. Experimental Comparisons

| Method | Policy parameters | Communication | Objective |
|---|---|---|---|
| Pretrained model | Shared | No | None |
| Individual RL | Shared | No | Individual reward |
| Standard MARL | Shared | No | Team reward |
| Polychromic MARL | Shared | No | Reward × diversity |
| Diverse MARL | Shared | No | Successful coverage |
| Diverse MARL + Comm. | Shared | Yes | Successful coverage |
| Diverse Population | Separate | No | Successful coverage |
| Diverse Population + Comm. | Separate | Yes | Successful coverage |

Initially, isolate the effect of the objective using shared policies without communication. Introduce communication and independently parameterized policies as subsequent ablations.

Additional controls should include entropy-regularized RL, uniform random branch assignment, and explicit nonredundant branch assignment. These distinguish learned diversity from simple stochasticity or hardcoded coordination.

## 7. Evaluation Metrics

### Task Performance

- Training and held-out ID team success.
- Zero-shot OOD team success.
- Individual agent success rate.
- Mean tokens and environment actions consumed.
- Adaptation efficiency following distribution shift (optional).

### Population Diversity

- Number of unique root branches explored.
- Number of unique terminal rooms reached.
- Number of distinct successfully completed strategies.
- Pairwise trajectory overlap.
- Entropy of the population's branch-selection distribution.
- Within-team diversity versus diversity across episodes.

### Mathematical Competence

- Per-family standalone problem-solving accuracy.
- Per-family forced-branch completion rate.
- Overlap in competencies across separately trained policies.
- Accuracy on unseen mathematical problem instances.

## 8. Expected Results

Experiment A should establish whether explicit diversity incentives improve OOD exploration coverage when training rewards provide weak incentives for diversification.

Experiment B should establish whether the same incentives encourage agents to acquire alternative competencies that would otherwise be neglected.

The desired result is comparable in-distribution performance but significantly higher OOD performance for diversity-aware MARL, potentially at the cost of slower initial learning.

All comparisons should use matched training rollout budgets, inference token budgets, model initialization, and evaluation seeds. Report results across at least five independent training seeds.

## 9. Implementation Order

1. Implement the vanilla graph environment and synchronous rollout harness.
2. Establish pretrained, individual RL, and standard team-reward baselines.
3. Implement successful strategy coverage and the polychromic objective.
4. Run the training exit-density sweep and sparse-exit evaluation.
5. Extend the environment with mathematical challenge generators and verifiers.
6. Calibrate mathematical difficulty and evaluate capability acquisition.
7. Introduce communication and independently parameterized policies.
8. Evaluate generalization, coordination, and population specialization independently.
