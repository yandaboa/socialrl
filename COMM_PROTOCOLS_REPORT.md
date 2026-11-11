# Zero-training communication protocols for team-of-8 math solving (Nov 3, 2026)

Everything below is zero training: each model is run as it is, in a team of 8 agents on one problem, under one of
seven communication protocols. The question was which (model, protocol) pairs already show usable multi-agent
behaviour that RL with the Poly-EPO set objective could strengthen.

Files: `sync_comm/` (all code), `sync_comm_protocols.png` (merged plot), `sync_comm/results/{node,vm}/` (scores,
judge clusters, DeepSeek audits `*audit*.md`), `board_test.png` (forced sequential board), `sync_comm/PROTOCOLS.md`
(exact prompts and budgets). All pickles with the raw transcripts are on the MI355X node under
`/root/work/sync_comm/out/` (Qwen3-family base models) and `/root/work/sync_comm/out_vm/` (everything run on the B300 VM).

## 1. Which base models have dormant multi-agent / communication capability?

| model | tool-call format | uses teammates' messages? | verdict |
|---|---|---|---|
| Qwen3-4B-Base | never the exact format; 53-56% emit tool-call-shaped JSON that a lenient regex recovers | no; messages generic, transcripts degrade into garbled or off-topic text in the multi-turn tool template | **no dormant capability.** Every protocol lowers pass@8 (MATH-500 0.794 → 0.729 with one sync round, 0.676 with two); the forced board also hurts (0.844 → 0.724). |
| Poly-EPO step 500 (our RL checkpoint from Qwen3-4B-Base) | 77-81% tool-call-shaped (RL made the format more reliable without ever training it), still never the exact format | weakly: it copies a teammate's intermediate result when one is shared, which raises convergence, not diversity | **partial.** Strategy sharing costs 10 points of accuracy (MATH-500 0.731 → 0.630). The one thing that works is the coordinator protocol: judge clusters 1.57 → 2.33 (MATH-500) and 2.04 → 2.98 (AIME25) at a 6-point accuracy cost, set score 0.227 → 0.274. The model can follow an assigned approach even though it cannot negotiate one. |
| Qwen3-4B post-trained (thinking off) | 99-100% valid tool calls | mostly no: the audit shows it acknowledges duplication ("all agents used the same approach, I need a different strategy") and then uses the same method anyway | **format yes, communication no.** One sync round: accuracy flat (0.806 vs 0.830), clusters 1.44 → 1.76. Coordinator: clusters 2.81, set score 0.251 → 0.391, accuracy -3 points. Only 44% stop to share a mid-solve insight; it prefers to keep solving. |
| Qwen3.5-4B-Base (thinking off) | 97-98% valid tool calls | yes: the audit rates coordination "clear" in every sampled team, 3.5 of 8 agents switch method because of teammates | **dormant capability present, not yet useful.** It communicates like the post-trained model and diversifies (MATH-500 judge clusters 1.46 → 2.23 with one sync round, 3.09 with a coordinator; set score 0.234 → 0.269 / 0.354) but pays in accuracy: mean@1 0.757 → 0.623 (sync), 0.681 (coordinator); pass@8 roughly flat (0.939 → 0.929 / 0.926). With the template's default thinking mode the base model thinks until the budget ends and returns empty solutions, so it must be run with thinking disabled. |
| Qwen3.5-4B post-trained (thinking off) | 99-100% | yes, explicitly ("I will stick with X, distinct from agents 2/4/5/7"), and it switches when a method is claimed | **the standout.** One sync round: accuracy flat (0.856 vs 0.850), pass@8 up (0.963 vs 0.952), clusters 1.47 → 2.43, set score 0.270 → 0.403. Mid-solve insight sharing: clusters 2.50, set score 0.427, and accuracy *up* (0.875). Coordinator: clusters 3.63, set score 0.471, accuracy -6 points. Answer critique: mean@1 0.850 → 0.935, pass@8 0.982. |
| Qwen3.5-9B (thinking off) | 99-100% | yes | **same pattern, larger.** Sync: clusters 1.34 → 2.18, set score 0.267 → 0.390, accuracy flat (0.896 vs 0.897), pass@8 0.974. Coordinator: clusters 3.90, set score 0.541, accuracy -4 points. |
| Qwen3.5-4B thinking on (12k budget) | 59% (the rest never finish thinking inside the message budget) | – | **inconclusive, budget-limited**: 77-95% of AIME25 generations hit the 12k cap. |

Short version: the Qwen3.5 family (base included) has the tool-calling format and genuinely reads teammates'
messages; the Qwen3 family does not, and our Poly-EPO checkpoint inherited that. The base-vs-post-trained gap within
Qwen3.5 is not format but *what to do with the information*: the base model switches methods and gets worse, the
post-trained model switches and stays as accurate.

## 2. Which communication schemes work?

Ordered by usefulness for a Poly-EPO style objective (correctness x number of distinct approaches), on the Qwen3.5 models:

1. **Mid-solve insight sharing** (`insight`): agents start solving, broadcast one concrete intermediate result through the tool, then finish while differing from teammates. On Qwen3.5-4B it is the only protocol that raises both diversity (clusters 1.47 → 2.50, set score 0.270 → 0.427) and accuracy (0.850 → 0.875, pass@8 0.967, AIME25 pass@8 0.388 → 0.475). It is the closest thing to the shared-scratchpad idea and needs only one short extra generation per agent. Compliance is the risk: 92-98% for Qwen3.5, 44% for Qwen3-4B, 40-63% for the Qwen3-family base models.
2. **Coordinator assignment** (`leader`): agent 1 assigns a different approach to everyone. Largest diversity gain on every model that can follow instructions (clusters 3.63 on Qwen3.5-4B, 3.90 on Qwen3.5-9B, 2.81 on Qwen3-4B, 2.33 on our Poly-EPO checkpoint) and the highest set scores (0.47 / 0.54 / 0.39 / 0.27), always with a 3-6 point accuracy cost because agents are pushed onto methods that suit the problem less. The set objective prices exactly that trade-off, and the coordinator is a clean RL target (one message per team, team reward as its credit). Costs one extra generation per team.
3. **One synchronous round** (`sync`, the protocol you asked for): accuracy-neutral, moderate diversity gain (clusters +1.0, set score +0.13 on Qwen3.5-4B). A second revise round (`sync2`) adds a little more diversity (2.61 clusters, set 0.428) for twice the message cost.
4. **Answer critique** (`critique`): everyone solves, then sees all 8 final answers and revises. Big accuracy and majority-vote gains on Qwen3.5-4B (MATH-500 mean@1 +8.5 points, AIME25 +12 points at 4k and +7 at 8k), but it *reduces* diversity (clusters 1.47 → 1.59 on MATH, 6.5 → 1.3 on AIME25 8k) because agents converge on the majority answer. Orthogonal to Poly-EPO; worth a final round if the goal is pass@1, not as the training-time protocol.
5. **Own-message-only control** (`private`): tells you the pure cost of the two-turn tool format. Zero for Qwen3.5 (0.865 vs 0.850), -4 to -10 points for the Qwen3-family base models.
6. **Forced sequential board** (`board_eval/`, AMD node, Qwen3-4B-Base and Poly-EPO step 500 only): hurts everything (Poly-EPO MATH-500 pass@8 0.908 → 0.851, clusters 1.62 → 1.41; base 0.844 → 0.724). Plans get copied verbatim; the board acts as a few-shot prompt, not a coordination device.

## 3. Recommended (model, protocol) pairings for RL

- **Qwen3.5-4B + insight** or **+ sync** with the Poly-EPO set reward. The behaviour we want already exists and is accuracy-neutral or positive; RL only has to amplify "switch when claimed" and penalise copying a teammate's result. The rollout is the existing `board_rollout.py` layout (round-1 prompt | tool call | injected tool result | solution, loss mask on model tokens) with the tool-call parse and a per-group barrier; the clustering judge already only sees solutions.
- **Qwen3.5-4B + coordinator** as a hierarchical variant: give the coordinator's message the team's set score as its reward (the other 7 get the usual within-set signal). It has the highest ceiling (set score 0.47 vs 0.27 independent) and the accuracy loss is the thing RL should learn to avoid.
- **Qwen3.5-4B-Base + sync** if you want the "RL from base" story: the format and the reactive behaviour are there, the model only needs to learn not to lose accuracy when it switches. Run it with thinking disabled.
- Qwen3.5-9B behaves like the 4B with a higher ceiling if the compute is available.
- Not recommended: Qwen3-4B-Base or Poly-EPO step 500 with any message protocol (RL would first have to teach the tool syntax and multi-turn robustness); Qwen3-4B post-trained for message protocols (it ignores them), although coordinator works on it.

## 4. Caveats

- **Budgets dominate AIME25.** With the 4096-token cap, 70-76% of Qwen3.5-4B AIME25 solutions are cut off (clip column); at 8k still ~50%. MATH-500 is clean (clip ≤ 0.2). Treat the AIME25 rows as directional; MATH-500 carries the conclusions. AIME25 judge clusters at 8k are inflated (6+ of 8) because truncated solutions each land in their own cluster.
- **Critique on AIME25 for the VM models** (Qwen3-4B, Qwen3.5-4B 4k/8k) was context-limited: 47-61% of revision turns hit the server's context window. The Qwen3-family base models' AIME25 critique rows were rerun with a 16k context and are clean; MATH-500 critique rows are clean for all models.
- AIME25 has 30 problems (8 teams each): pass@8 SE is ±0.07-0.08. MATH-500 uses 4 teams per problem for indep/private/sync and 2 for the other protocols.
- Judge clusters come from Qwen3-4B-Instruct-2507 with the training clustering prompt; the Poly-EPO set score is the mean over 4-subsets of (mean correctness x unique clusters / 4).
- Thinking-mode runs are inconclusive (budget-limited). All post-trained Qwen3/Qwen3.5 numbers are with thinking disabled.
- The DeepSeek audit (`openrelay/deepseek-v4.1-flash-abliterated`, 4 teams per run, same team indices across protocols) is the source of every qualitative claim above; summaries are in `results/*/\*audit*.md`.

## 5. Infrastructure validation (B300 vs the MI355X known-good)

The B300 stack (vLLM 0.11 for Qwen3, vLLM 0.33 for Qwen3.5, flash-attn, Triton ptxas pin) reproduces the AMD Poly-EPO
step-500 validation within noise: MATH-500 mean@16 0.741 vs 0.742, AIME25 0.060 vs 0.054, BeyondAIME 0.033 vs 0.036,
Minerva 0.350 vs 0.351; two training steps gave response length 1,195, entropy 259/242, 2.3/2.2 clusters per prompt and
a sampler-trainer log-prob gap (`rollout_probs_diff_mean`) of 0.004. The run OOMed at step 3 with the judge co-located
at 30% GPU memory, so a future RL run on B300 needs the judge at ≤ 15% or on its own GPU.

## 6. Full tables

### MATH-500

| model | protocol | tool-call | mean@1 | pass@8 (±SE) | maj@8 | judge clusters /8 | set score | len | clip |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-4B-Base | independent | 0.00 | 0.304 | 0.794±0.015 | 0.608 | 1.51 | 0.091 | 962 | 0.21 |
| Qwen3-4B-Base | own msg only | 0.56 | 0.260 | 0.746±0.015 | 0.557 | 1.77 | 0.086 | 1009 | 0.26 |
| Qwen3-4B-Base | 1 sync round | 0.56 | 0.272 | 0.729±0.016 | 0.541 | 1.89 | 0.094 | 1080 | 0.29 |
| Qwen3-4B-Base | 2 sync rounds | 0.56 | 0.217 | 0.676±0.017 | 0.478 | 1.88 | 0.076 | 1267 | 0.40 |
| Qwen3-4B-Base | coordinator | 0.07 | 0.262 | 0.763±0.017 | 0.538 | 1.92 | 0.091 | 898 | 0.19 |
| Qwen3-4B-Base | mid-solve insight | 0.54 | 0.260 | 0.725±0.017 | 0.519 | 1.92 | 0.090 | 1127 | 0.31 |
| Qwen3-4B-Base | see answers, revise | 0.00 | 0.349 | 0.798±0.016 | 0.632 | 1.59 | 0.107 | 1114 | 0.31 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | independent | 0.00 | 0.731 | 0.904±0.012 | 0.806 | 1.57 | 0.227 | 752 | 0.04 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | own msg only | 0.81 | 0.635 | 0.872±0.014 | 0.757 | 1.67 | 0.207 | 675 | 0.03 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | 1 sync round | 0.81 | 0.630 | 0.858±0.013 | 0.737 | 1.70 | 0.208 | 670 | 0.03 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | 2 sync rounds | 0.81 | 0.595 | 0.829±0.015 | 0.719 | 1.73 | 0.204 | 804 | 0.09 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | coordinator | 0.10 | 0.669 | 0.889±0.013 | 0.792 | 2.33 | 0.274 | 880 | 0.05 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | mid-solve insight | 0.63 | 0.637 | 0.861±0.014 | 0.721 | 1.53 | 0.196 | 619 | 0.04 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | see answers, revise | 0.00 | 0.741 | 0.895±0.013 | 0.803 | 1.33 | 0.207 | 386 | 0.02 |
| Qwen3-4B post-trained (no think) | independent | 0.00 | 0.830 | 0.945±0.009 | 0.877 | 1.44 | 0.251 | 859 | 0.01 |
| Qwen3-4B post-trained (no think) | own msg only | 1.00 | 0.813 | 0.942±0.009 | 0.861 | 1.52 | 0.251 | 627 | 0.00 |
| Qwen3-4B post-trained (no think) | 1 sync round | 1.00 | 0.806 | 0.940±0.009 | 0.864 | 1.76 | 0.285 | 641 | 0.00 |
| Qwen3-4B post-trained (no think) | 2 sync rounds | 1.00 | 0.798 | 0.924±0.011 | 0.848 | 1.53 | 0.250 | 603 | 0.00 |
| Qwen3-4B post-trained (no think) | coordinator | 0.12 | 0.798 | 0.950±0.009 | 0.879 | 2.81 | 0.391 | 946 | 0.01 |
| Qwen3-4B post-trained (no think) | mid-solve insight | 0.44 | 0.829 | 0.940±0.009 | 0.880 | 1.77 | 0.302 | 646 | 0.00 |
| Qwen3-4B post-trained (no think) | see answers, revise | 0.00 | 0.845 | 0.950±0.009 | 0.894 | 1.29 | 0.230 | 256 | 0.00 |
| Qwen3.5-4B-Base (no think) | independent | 0.00 | 0.757 | 0.939±0.010 | 0.871 | 1.46 | 0.234 | 1620 | 0.19 |
| Qwen3.5-4B-Base (no think) | 1 sync round | 0.98 | 0.623 | 0.929±0.010 | 0.840 | 2.23 | 0.269 | 1531 | 0.17 |
| Qwen3.5-4B-Base (no think) | coordinator | 0.11 | 0.681 | 0.926±0.010 | 0.843 | 3.09 | 0.354 | 1629 | 0.18 |
| Qwen3.5-4B-Base (think default) | independent | 0.00 | 0.731 | 0.848±0.015 | 0.833 | 1.28 | 0.222 | 2120 | 0.26 |
| Qwen3.5-4B-Base (think default) | own msg only | 0.55 | 0.583 | 0.845±0.016 | 0.829 | 1.78 | 0.239 | 2633 | 0.37 |
| Qwen3.5-4B-Base (think default) | 1 sync round | 0.55 | 0.362 | 0.798±0.016 | 0.779 | 1.90 | 0.166 | 3494 | 0.62 |
| Qwen3.5-4B-Base (think default) | coordinator | 0.07 | 0.620 | 0.853±0.016 | 0.840 | 2.11 | 0.286 | 2673 | 0.37 |
| Qwen3.5-4B-Base (think default) | mid-solve insight | 0.40 | 0.448 | 0.822±0.016 | 0.803 | 1.93 | 0.200 | 3250 | 0.53 |
| Qwen3.5-4B (no think, 4k) | independent | 0.00 | 0.850 | 0.952±0.008 | 0.928 | 1.47 | 0.270 | 1688 | 0.17 |
| Qwen3.5-4B (no think, 4k) | own msg only | 1.00 | 0.865 | 0.967±0.007 | 0.944 | 1.59 | 0.294 | 1270 | 0.11 |
| Qwen3.5-4B (no think, 4k) | 1 sync round | 1.00 | 0.856 | 0.963±0.007 | 0.936 | 2.43 | 0.403 | 1645 | 0.14 |
| Qwen3.5-4B (no think, 4k) | 2 sync rounds | 1.00 | 0.860 | 0.963±0.007 | 0.941 | 2.61 | 0.428 | 1642 | 0.14 |
| Qwen3.5-4B (no think, 4k) | coordinator | 0.12 | 0.787 | 0.951±0.008 | 0.911 | 3.63 | 0.471 | 1997 | 0.22 |
| Qwen3.5-4B (no think, 4k) | mid-solve insight | 0.98 | 0.875 | 0.967±0.007 | 0.941 | 2.50 | 0.427 | 1528 | 0.12 |
| Qwen3.5-4B (no think, 4k) | see answers, revise | 0.00 | 0.935 | 0.982±0.005 | 0.962 | 1.59 | 0.322 | 831 | 0.06 |
| Qwen3.5-9B (no think) | independent | 0.00 | 0.897 | 0.965±0.008 | 0.944 | 1.34 | 0.267 | 1499 | 0.11 |
| Qwen3.5-9B (no think) | 1 sync round | 1.00 | 0.896 | 0.974±0.006 | 0.953 | 2.18 | 0.390 | 1438 | 0.10 |
| Qwen3.5-9B (no think) | coordinator | 0.12 | 0.856 | 0.971±0.007 | 0.940 | 3.90 | 0.541 | 1803 | 0.15 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | independent | 0.00 | 0.830 | 0.949±0.009 | 0.920 | 1.53 | 0.270 | 1721 | 0.19 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | 1 sync round | 0.98 | 0.810 | 0.963±0.008 | 0.939 | 2.35 | 0.368 | 1678 | 0.17 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | coordinator | 0.12 | 0.737 | 0.942±0.009 | 0.896 | 3.32 | 0.412 | 2009 | 0.25 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | mid-solve insight | 0.99 | 0.823 | 0.961±0.008 | 0.936 | 2.41 | 0.387 | 1598 | 0.16 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | async messaging | 0.71 | 0.747 | 0.941±0.009 | 0.902 | 1.30 | 0.220 | 1652 | 0.20 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | async + opening claim | 0.97 | 0.733 | 0.953±0.009 | 0.912 | 1.40 | 0.228 | 1675 | 0.23 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | independent | 0.00 | 0.849 | 0.948±0.008 | 0.921 | 1.55 | 0.279 | 1691 | 0.17 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | async messaging | 0.72 | 0.863 | 0.953±0.008 | 0.913 | 1.31 | 0.254 | 1512 | 0.12 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | async + opening claim | 0.97 | 0.852 | 0.960±0.008 | 0.922 | 1.37 | 0.261 | 1447 | 0.14 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | s3 swarm harness (teams of 8) | 0.07 | 0.891 | 0.961±0.008 | 0.943 | 1.30 | 0.260 | 1563 | 0.13 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | s3 prompt, messaging removed | 0.00 | 0.877 | 0.959±0.008 | 0.944 | 1.25 | 0.252 | 1641 | 0.14 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | s3 harness, teams of 4 | 0.07 | 0.883 | 0.953±0.009 | 0.931 | 1.15 | 0.251 | 1578 | 0.13 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | s3 harness, teams of 16 | 0.06 | 0.897 | 0.984±0.006 | 0.948 | 1.51 | 0.266 | 1516 | 0.11 |

### AIME25

| model | protocol | tool-call | mean@1 | pass@8 (±SE) | maj@8 | judge clusters /8 | set score | len | clip |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-4B-Base | independent | 0.00 | 0.016 | 0.096±0.033 | 0.037 | 1.57 | 0.006 | 1094 | 0.23 |
| Qwen3-4B-Base | own msg only | 0.53 | 0.007 | 0.054±0.023 | 0.008 | 1.75 | 0.003 | 1089 | 0.25 |
| Qwen3-4B-Base | 1 sync round | 0.53 | 0.009 | 0.058±0.017 | 0.008 | 2.00 | 0.004 | 1146 | 0.28 |
| Qwen3-4B-Base | 2 sync rounds | 0.53 | 0.007 | 0.046±0.021 | 0.008 | 1.80 | 0.002 | 1299 | 0.38 |
| Qwen3-4B-Base | coordinator | 0.06 | 0.013 | 0.083±0.031 | 0.017 | 1.95 | 0.005 | 1060 | 0.22 |
| Qwen3-4B-Base | mid-solve insight | 0.51 | 0.008 | 0.054±0.021 | 0.008 | 2.01 | 0.003 | 1188 | 0.32 |
| Qwen3-4B-Base | see answers, revise | 0.00 | 0.020 | 0.104±0.037 | 0.042 | 1.63 | 0.006 | 1183 | 0.32 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | independent | 0.00 | 0.061 | 0.188±0.056 | 0.113 | 2.04 | 0.024 | 1267 | 0.12 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | own msg only | 0.76 | 0.025 | 0.125±0.044 | 0.046 | 1.98 | 0.011 | 975 | 0.06 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | 1 sync round | 0.77 | 0.024 | 0.100±0.046 | 0.050 | 1.88 | 0.009 | 962 | 0.06 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | 2 sync rounds | 0.78 | 0.019 | 0.108±0.046 | 0.033 | 1.91 | 0.007 | 1022 | 0.11 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | coordinator | 0.10 | 0.055 | 0.167±0.056 | 0.108 | 2.98 | 0.024 | 1350 | 0.16 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | mid-solve insight | 0.40 | 0.031 | 0.108±0.044 | 0.046 | 1.69 | 0.011 | 875 | 0.06 |
| Poly-EPO step 500 (RL from Qwen3-4B-Base) | see answers, revise | 0.00 | 0.061 | 0.200±0.058 | 0.113 | 1.49 | 0.019 | 592 | 0.03 |
| Qwen3-4B post-trained (no think) | independent | 0.00 | 0.195 | 0.371±0.075 | 0.242 | 1.79 | 0.063 | 2378 | 0.15 |
| Qwen3-4B post-trained (no think) | own msg only | 0.99 | 0.186 | 0.312±0.075 | 0.254 | 2.04 | 0.062 | 1518 | 0.01 |
| Qwen3-4B post-trained (no think) | 1 sync round | 0.99 | 0.193 | 0.350±0.071 | 0.258 | 2.13 | 0.063 | 1547 | 0.01 |
| Qwen3-4B post-trained (no think) | 2 sync rounds | 0.99 | 0.185 | 0.329±0.071 | 0.254 | 1.91 | 0.061 | 1380 | 0.00 |
| Qwen3-4B post-trained (no think) | coordinator | 0.12 | 0.202 | 0.350±0.073 | 0.250 | 2.68 | 0.081 | 2308 | 0.10 |
| Qwen3-4B post-trained (no think) | mid-solve insight | 0.44 | 0.196 | 0.296±0.075 | 0.242 | 1.84 | 0.056 | 1505 | 0.02 |
| Qwen3-4B post-trained (no think) | see answers, revise | 0.00 | 0.209 | 0.371±0.075 | 0.246 | 2.23 | 0.061 | 543 | 0.00 |
| Qwen3.5-4B-Base (no think) | independent | 0.00 | 0.205 | 0.371±0.079 | 0.283 | 1.42 | 0.056 | 3269 | 0.65 |
| Qwen3.5-4B-Base (no think) | 1 sync round | 0.97 | 0.114 | 0.287±0.071 | 0.212 | 2.20 | 0.042 | 2950 | 0.54 |
| Qwen3.5-4B-Base (no think) | coordinator | 0.12 | 0.153 | 0.354±0.075 | 0.233 | 3.21 | 0.064 | 3069 | 0.58 |
| Qwen3.5-4B-Base (think default) | independent | 0.00 | 0.134 | 0.237±0.073 | 0.233 | 0.77 | 0.035 | 3911 | 0.86 |
| Qwen3.5-4B-Base (think default) | own msg only | 0.11 | 0.108 | 0.242±0.073 | 0.242 | 0.81 | 0.034 | 3963 | 0.88 |
| Qwen3.5-4B-Base (think default) | 1 sync round | 0.11 | 0.059 | 0.208±0.067 | 0.204 | 0.80 | 0.018 | 4023 | 0.93 |
| Qwen3.5-4B-Base (think default) | coordinator | 0.02 | 0.128 | 0.237±0.075 | 0.237 | 0.78 | 0.037 | 3936 | 0.87 |
| Qwen3.5-4B-Base (think default) | mid-solve insight | 0.02 | 0.101 | 0.225±0.073 | 0.225 | 0.79 | 0.029 | 3958 | 0.89 |
| Qwen3.5-4B (no think, 4k) | independent | 0.00 | 0.227 | 0.388±0.085 | 0.325 | 1.20 | 0.061 | 3590 | 0.76 |
| Qwen3.5-4B (no think, 4k) | own msg only | 0.99 | 0.247 | 0.442±0.081 | 0.362 | 1.35 | 0.070 | 3350 | 0.68 |
| Qwen3.5-4B (no think, 4k) | 1 sync round | 0.99 | 0.244 | 0.392±0.081 | 0.346 | 1.48 | 0.079 | 3450 | 0.70 |
| Qwen3.5-4B (no think, 4k) | 2 sync rounds | 0.99 | 0.259 | 0.412±0.079 | 0.362 | 1.53 | 0.082 | 3404 | 0.69 |
| Qwen3.5-4B (no think, 4k) | coordinator | 0.12 | 0.218 | 0.362±0.081 | 0.312 | 2.91 | 0.094 | 3657 | 0.75 |
| Qwen3.5-4B (no think, 4k) | mid-solve insight | 0.92 | 0.269 | 0.475±0.077 | 0.417 | 1.43 | 0.097 | 3504 | 0.71 |
| Qwen3.5-4B (no think, 4k) | see answers, revise | 0.00 | 0.346 | 0.533±0.079 | 0.492 | 1.12 | 0.091 | 2229 | 0.61 |
| Qwen3.5-4B (no think, 8k) | independent | 0.00 | 0.396 | 0.604±0.079 | 0.571 | 6.46 | 0.251 | 6483 | 0.64 |
| Qwen3.5-4B (no think, 8k) | own msg only | 0.99 | 0.376 | 0.629±0.075 | 0.546 | 5.82 | 0.200 | 5859 | 0.51 |
| Qwen3.5-4B (no think, 8k) | 1 sync round | 0.99 | 0.411 | 0.679±0.071 | 0.629 | 6.11 | 0.249 | 6049 | 0.52 |
| Qwen3.5-4B (no think, 8k) | 2 sync rounds | 0.99 | 0.403 | 0.629±0.079 | 0.579 | 5.91 | 0.233 | 5762 | 0.47 |
| Qwen3.5-4B (no think, 8k) | coordinator | 0.12 | 0.367 | 0.596±0.073 | 0.529 | 6.83 | 0.264 | 6444 | 0.60 |
| Qwen3.5-4B (no think, 8k) | mid-solve insight | 0.92 | 0.426 | 0.637±0.081 | 0.592 | 6.03 | 0.246 | 5964 | 0.50 |
| Qwen3.5-4B (no think, 8k) | see answers, revise | 0.00 | 0.464 | 0.654±0.075 | 0.608 | 1.27 | 0.128 | 1963 | 0.46 |
| Qwen3.5-9B (no think) | independent | 0.00 | 0.296 | 0.408±0.083 | 0.383 | 1.21 | 0.080 | 3476 | 0.68 |
| Qwen3.5-9B (no think) | 1 sync round | 0.99 | 0.290 | 0.454±0.081 | 0.392 | 1.45 | 0.097 | 3433 | 0.67 |
| Qwen3.5-9B (no think) | coordinator | 0.12 | 0.256 | 0.417±0.083 | 0.367 | 2.95 | 0.129 | 3572 | 0.71 |
| Qwen3.5-4B (think, 12k) | independent | 0.00 | 0.094 | 0.200±0.067 | 0.196 | 0.76 | 0.026 | 11986 | 0.91 |
| Qwen3.5-4B (think, 12k) | 1 sync round | 0.59 | 0.233 | 0.383±0.083 | 0.379 | 1.20 | 0.107 | 11495 | 0.76 |
| Qwen3.5-4B (think, 12k) | coordinator | 0.12 | 0.048 | 0.146±0.056 | 0.146 | 0.85 | 0.019 | 12163 | 0.95 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | independent | 0.00 | 0.334 | 0.562±0.077 | 0.508 | 5.93 | 0.202 | 6627 | 0.69 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | 1 sync round | 0.99 | 0.384 | 0.621±0.079 | 0.567 | 6.39 | 0.246 | 6137 | 0.54 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | mid-solve insight | 0.99 | 0.424 | 0.662±0.073 | 0.592 | 5.97 | 0.249 | 5826 | 0.49 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | async messaging | 0.43 | 0.274 | 0.562±0.081 | 0.463 | 4.72 | 0.126 | 6287 | 0.66 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k) | async + opening claim | 0.98 | 0.236 | 0.512±0.077 | 0.404 | 4.03 | 0.099 | 6433 | 0.68 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | s3 swarm harness (teams of 8) | 0.07 | 0.432 | 0.625±0.077 | 0.592 | 1.33 | 0.122 | 6790 | 0.53 |

### DeepSeek audit aggregates (4 sampled teams per run)

| run | teams | coordination clear/weak/none | agents switched method because of teammates (/8) | distinct methods in solutions | copying or degenerate text (teams) | judge: communication helped yes/no/unclear |
|---|---|---|---|---|---|---|
| qwen3_4b_base__aime25__critique | 4 | 1/3/0 | 0.0 | 2.8 | 4/4 | 0/4/0 |
| qwen3_4b_base__aime25__insight | 4 | 3/1/0 | 0.5 | 2.8 | 4/4 | 1/3/0 |
| qwen3_4b_base__aime25__leader | 4 | 0/1/3 | 0.0 | 2.8 | 4/4 | 0/4/0 |
| qwen3_4b_base__aime25__private | 4 | 1/2/1 | 0.2 | 4.8 | 4/4 | 0/3/1 |
| qwen3_4b_base__aime25__sync | 4 | 3/0/1 | 0.5 | 3.2 | 4/4 | 1/3/0 |
| qwen3_4b_base__aime25__sync2 | 4 | 2/2/0 | 0.5 | 3.0 | 4/4 | 0/4/0 |
| qwen3_4b_base__math_500__critique | 4 | 1/2/1 | 0.0 | 2.8 | 4/4 | 2/2/0 |
| qwen3_4b_base__math_500__insight | 4 | 3/1/0 | 0.2 | 2.2 | 4/4 | 0/3/1 |
| qwen3_4b_base__math_500__leader | 4 | 1/3/0 | 0.0 | 2.0 | 4/4 | 0/3/1 |
| qwen3_4b_base__math_500__private | 4 | 0/2/2 | 0.2 | 2.5 | 4/4 | 0/4/0 |
| qwen3_4b_base__math_500__sync | 4 | 2/1/1 | 0.5 | 2.8 | 4/4 | 0/3/1 |
| qwen3_4b_base__math_500__sync2 | 4 | 3/1/0 | 0.0 | 2.0 | 4/4 | 0/1/3 |
| polyepo_500__aime25__critique | 4 | 0/4/0 | 0.0 | 3.2 | 4/4 | 0/4/0 |
| polyepo_500__aime25__insight | 4 | 4/0/0 | 2.8 | 3.2 | 4/4 | 0/4/0 |
| polyepo_500__aime25__leader | 4 | 0/2/2 | 0.0 | 4.0 | 4/4 | 0/3/1 |
| polyepo_500__aime25__private | 4 | 2/2/0 | 0.2 | 4.0 | 4/4 | 0/4/0 |
| polyepo_500__aime25__sync | 4 | 4/0/0 | 1.2 | 2.2 | 4/4 | 1/3/0 |
| polyepo_500__aime25__sync2 | 3 | 2/1/0 | 1.3 | 1.7 | 3/3 | 0/3/0 |
| polyepo_500__math_500__critique | 4 | 2/2/0 | 0.0 | 2.0 | 4/4 | 1/3/0 |
| polyepo_500__math_500__insight | 4 | 3/1/0 | 1.0 | 2.5 | 4/4 | 3/1/0 |
| polyepo_500__math_500__leader | 4 | 2/2/0 | 0.0 | 3.0 | 0/4 | 2/1/1 |
| polyepo_500__math_500__private | 4 | 1/2/1 | 0.2 | 2.5 | 4/4 | 0/4/0 |
| polyepo_500__math_500__sync | 4 | 2/1/1 | 0.2 | 2.8 | 4/4 | 1/2/1 |
| polyepo_500__math_500__sync2 | 4 | 1/3/0 | 1.0 | 1.8 | 4/4 | 1/3/0 |
| qwen3_4b__aime25__insight | 3 | 2/1/0 | 0.0 | 1.3 | 1/3 | 0/3/0 |
| qwen3_4b__aime25__leader | 4 | 2/2/0 | 0.0 | 3.0 | 0/4 | 0/3/1 |
| qwen3_4b__aime25__private | 4 | 0/0/4 | 0.0 | 3.2 | 2/4 | 0/4/0 |
| qwen3_4b__aime25__sync | 4 | 1/1/2 | 0.0 | 2.5 | 1/4 | 0/4/0 |
| qwen3_4b__aime25__sync2 | 4 | 0/3/1 | 0.0 | 3.0 | 3/4 | 0/4/0 |
| qwen3_4b__math_500__critique | 4 | 0/4/0 | 0.0 | 1.2 | 1/4 | 1/2/1 |
| qwen3_4b__math_500__insight | 4 | 4/0/0 | 2.5 | 2.2 | 2/4 | 2/0/2 |
| qwen3_4b__math_500__leader | 4 | 0/3/1 | 0.0 | 3.2 | 1/4 | 2/2/0 |
| qwen3_4b__math_500__private | 4 | 0/0/4 | 0.0 | 1.2 | 1/4 | 0/4/0 |
| qwen3_4b__math_500__sync | 4 | 1/1/2 | 1.0 | 1.8 | 2/4 | 1/3/0 |
| qwen3_4b__math_500__sync2 | 4 | 0/1/3 | 0.0 | 1.0 | 3/4 | 0/4/0 |
| qwen3p5_4b_base_nt__aime25__leader | 4 | 2/2/0 | 0.8 | 5.2 | 3/4 | 2/0/2 |
| qwen3p5_4b_base_nt__aime25__sync | 4 | 4/0/0 | 3.5 | 3.5 | 2/4 | 0/2/2 |
| qwen3p5_4b_base_nt__math_500__sync | 4 | 4/0/0 | 3.5 | 3.2 | 3/4 | 2/2/0 |
| qwen3p5_4b_base__aime25__insight | 4 | 0/0/4 | 0.0 | 0.0 | 4/4 | 0/4/0 |
| qwen3p5_4b_base__aime25__leader | 4 | 0/0/4 | 0.0 | 0.0 | 4/4 | 0/4/0 |
| qwen3p5_4b_base__aime25__private | 4 | 0/0/4 | 0.0 | 0.2 | 4/4 | 0/4/0 |
| qwen3p5_4b_base__aime25__sync | 4 | 0/0/4 | 0.0 | 0.2 | 4/4 | 0/4/0 |
| qwen3p5_4b_base__math_500__insight | 4 | 1/1/2 | 1.0 | 1.8 | 4/4 | 1/2/1 |
| qwen3p5_4b_base__math_500__leader | 4 | 0/1/3 | 0.0 | 2.2 | 2/4 | 1/3/0 |
| qwen3p5_4b_base__math_500__private | 4 | 0/0/4 | 0.0 | 1.8 | 3/4 | 0/4/0 |
| qwen3p5_4b_base__math_500__sync | 4 | 3/0/1 | 1.0 | 1.8 | 4/4 | 3/1/0 |
| qwen3p5_4b__aime25__insight | 4 | 4/0/0 | 2.5 | 2.8 | 3/4 | 2/0/2 |
| qwen3p5_4b__aime25__leader | 4 | 1/1/2 | 0.0 | 4.5 | 0/4 | 1/3/0 |
| qwen3p5_4b__aime25__private | 4 | 0/1/3 | 0.0 | 3.8 | 2/4 | 0/4/0 |
| qwen3p5_4b__aime25__sync | 4 | 4/0/0 | 1.8 | 3.2 | 2/4 | 3/0/1 |
| qwen3p5_4b__aime25__sync2 | 3 | 2/1/0 | 1.0 | 3.3 | 1/3 | 1/2/0 |
| qwen3p5_4b__math_500__critique | 4 | 4/0/0 | 1.8 | 2.0 | 0/4 | 3/1/0 |
| qwen3p5_4b__math_500__insight | 3 | 3/0/0 | 4.0 | 2.0 | 1/3 | 2/0/1 |
| qwen3p5_4b__math_500__leader | 4 | 4/0/0 | 0.2 | 4.5 | 0/4 | 2/2/0 |
| qwen3p5_4b__math_500__private | 4 | 0/1/3 | 0.5 | 2.8 | 1/4 | 0/3/1 |
| qwen3p5_4b__math_500__sync | 4 | 3/1/0 | 2.8 | 2.5 | 1/4 | 3/1/0 |
| qwen3p5_4b__math_500__sync2 | 4 | 4/0/0 | 2.5 | 2.2 | 2/4 | 2/1/1 |
| qwen3p5_4b_8k__aime25__insight | 4 | 4/0/0 | 2.8 | 3.5 | 2/4 | 1/0/3 |
| qwen3p5_4b_8k__aime25__leader | 3 | 1/1/1 | 0.0 | 4.3 | 1/3 | 1/2/0 |
| qwen3p5_4b_8k__aime25__private | 4 | 0/2/2 | 0.0 | 3.5 | 1/4 | 0/4/0 |
| qwen3p5_4b_8k__aime25__sync | 3 | 3/0/0 | 0.7 | 2.3 | 0/3 | 1/2/0 |
| qwen3p5_4b_8k__aime25__sync2 | 4 | 3/0/1 | 2.2 | 2.5 | 1/4 | 2/2/0 |
| qwen3p5_9b__aime25__leader | 3 | 3/0/0 | 0.3 | 5.7 | 0/3 | 2/1/0 |
| qwen3p5_9b__aime25__sync | 4 | 4/0/0 | 2.0 | 2.8 | 0/4 | 2/2/0 |
| qwen3p5_9b__math_500__leader | 4 | 3/1/0 | 0.2 | 4.0 | 0/4 | 3/0/1 |
| qwen3p5_9b__math_500__sync | 4 | 4/0/0 | 3.0 | 2.2 | 2/4 | 3/0/1 |
| qwen3p5_4b_think__aime25__leader | 4 | 0/0/4 | 0.0 | 0.0 | 4/4 | 0/2/2 |
| qwen3p5_4b_think__aime25__sync | 4 | 2/0/2 | 0.2 | 0.8 | 4/4 | 1/3/0 |
| qwen3p5_4b_v019__math_500__async | 6 | 5/0/1 | 0.7 | 2.2 | 3/6 | 3/2/1 |
| qwen3p5_4b_v019__math_500__async_claim | 6 | 4/2/0 | 0.5 | 1.7 | 5/6 | 2/3/1 |
| qwen3p5_4b_v019__math_500__sync | 6 | 6/0/0 | 2.7 | 1.8 | 3/6 | 2/2/2 |
| qwen3p5_4b_v029__math_500__async | 7 | 7/0/0 | 1.0 | 1.9 | 4/7 | 4/0/3 |
| qwen3p5_4b_v029__math_500__async_claim | 8 | 4/2/2 | 0.8 | 1.4 | 1/8 | 3/5/0 |

## 7. Asynchronous messaging (Nov 5, 2026 follow-up)

The synchronous rounds force a schedule. The follow-up protocol gives every agent three tools while it solves: `send_message(to, message)` (to "all" or specific agents; the result also returns the inbox), `check_inbox()`, and `wait_for_messages()` (blocks until a teammate writes, token-clock timeout). Messages addressed to an agent are also *pushed* into its running text at the next paragraph break as a `<tool_response>` block inside the open assistant turn (implemented with a `"\n\n"` stop string and a resubmit, prefix-cached; no stream aborts). Logical time is the agent's own generated-token count, so delivery does not depend on wall-clock scheduling. Two conditions: `async` (nobody is told when to talk) and `async_claim` (the user turn asks for one opening send announcing the approach). Code: `sync_comm/gen_async.py`; transcripts and timelines: `https://tyler-ms-7d86.tailf84859.ts.net/transcripts/async.html`.

Qwen3.5-4B zero-shot, MATH-500, 2 teams per problem, same stack for every row (MI355X, vLLM 0.29 image, judge = Qwen3-4B-Instruct-2507):

| protocol | agents sending ≥1 msg | mean@1 | pass@8 | maj@8 | judge clusters /8 | set score | msgs sent / agent | pushed interruptions / agent |
|---|---|---|---|---|---|---|---|---|
| independent | – | 0.849 | 0.948 | 0.921 | 1.55 | 0.279 | – | – |
| async (free) | 0.72 | **0.863** | 0.953 | 0.913 | **1.31** | 0.254 | 2.6 | 3.3 |
| async + opening claim | 0.97 | 0.852 | 0.960 | 0.922 | 1.37 | 0.261 | 1.5 | 2.6 |

What the model does with the freedom: 97% of teams talk without being told to (21 messages per team in `async`, 12 in `async_claim`), 56% of teams use `wait_for_messages`, but only 1.6% of messages are addressed to a specific agent. The DeepSeek audit of 24 sampled teams describes the same pattern in every team: agents announce an approach, then spend the rest of the exchange confirming each other's intermediate results and converging on the first method that produced an answer ("Agent 4 has provided a very clear path: ..."). Accuracy is unchanged or slightly up (the exchange works as a verification channel), diversity goes *down* (clusters 1.55 → 1.31): zero-shot, the model uses communication for consensus, not for coverage. That is the opposite of the Poly-EPO objective and exactly the behaviour RL has to reverse, with the format (tool calls, inbox handling, resuming after an interruption: <1% restarts) already in place.

Stack caveat: the first pass of this eval ran on AMD's vLLM 0.19 image and produced 2% (independent) to 14% (async) degenerate "!!!!" outputs plus GPU memory faults under load; those rows (`qwen3p5_4b_v019`) are kept in the tables for completeness but the clean vLLM 0.29 rows above are the ones to use. The VM runs (vLLM 0.33) never showed the degeneration.

## 8. RL on the async protocol (running)

`sync_comm/async_rl/` trains Qwen3.5-4B with the Poly-EPO set objective on teams of 8 asynchronously-messaging agents, with agent ids drawn at random from 1..128 per team (the prompt says "You are agent 97 of a team of 8 agents (agents 4, 17, ...)") so the policy does not overfit to "agent 1" and can be evaluated on larger teams. Trajectory = prompt | generated tokens (loss) | injected inbox/tool text (masked) | ...; rewards = math_verify correctness; clusters from the training judge; advantages = Poly-EPO 4-subset set scores minus their mean; PPO-clip 0.2/0.28 with dual clip, seq-mean-token-sum-norm, lr 1e-6, grad clip 0.3, 64 prompts × 8 agents per step in two mini-batches; weights are exported in bf16 after every step and hot-reloaded into the three vLLM policy servers. Metrics land in `/root/work/ckpt/async_rl/metrics.jsonl` on the node (eval every 10 steps on 100 MATH-500 problems: accuracy, clusters, set score, messages per agent).

## 9. The s³ swarm harness (scalingswarms.com), zero-shot (Nov 6, 2026)

`sync_comm/gen_s3.py` re-implements the harness of *s³: Simple Scaling of Swarms via Cooperative Multi-agent RL* (Appendix F/G) for our math setting: tools `message(to, text)` (one named teammate or `all`; delivery immediate; sending does not read), `read_messages()` (up to 16 unread, marks them read) and `check_notifications()`; names sampled from agent_1..agent_64 with teammates listed in shuffled order; generation requested in pieces of at most 1,024 tokens; a notification with unread counts by sender (never contents) appended as a tool output at the next piece boundary or with the next tool result; agents that end a response without a tool call go idle and are woken by new messages; when every agent is idle or finished, each agent without a boxed answer is asked once for its final answer with a reserved 1,024-token allowance. The system prompt is the paper's collaboration prompt, notification rules and idleness rules verbatim, plus task rules written in the same style for math (team succeeds if any agent is correct; different approaches are worth more). The control `s3_nocomm` is the paper's "− communication" condition: same prompt with the messaging text and tools removed. Allowance 4,096 work tokens on MATH-500 (8,192 on AIME25), temperature 1. Transcripts: `https://tyler-ms-7d86.tailf84859.ts.net/transcripts/s3.html`.

**Qwen3.5-4B does almost nothing with the harness zero-shot.** On MATH-500 with teams of 8 it sends 0.10 messages per agent (0.8 per team; 68% of teams are completely silent; 87% of messages are broadcasts), reads its inbox 0.18 times per agent, and 86% of agents finish with a boxed answer inside their work allowance without ever going idle. Teams of 4 and 16 behave the same (0.12 and 0.08 messages per agent). The paper reports the same picture for its untrained base models (Qwen3-0.6B/1.7B): the harness only becomes useful after RL. The messages that are sent are either an opening "I am starting to analyse ..." broadcast or a finished solution; when a message is read, the reader ends with the sender's answer 94% of the time, so the channel works as an answer relay, not as a division of labour. One pathology shows up in 0.2% of agents: a read-loop that polls an empty inbox hundreds of times (max 239 calls), exactly the behaviour the paper's prompt warns against.

**Accuracy and diversity** (table 9 below, same stack as the async rows): with messaging on versus the no-messaging control, mean@1 0.891 vs 0.877, pass@8 0.961 vs 0.959, judge clusters and set score within noise of each other. Against the plain independent baseline (0.849 / 1.55 clusters / 0.279), the s³ prompts raise accuracy by about 4 points and lower diversity (1.30 clusters, set score 0.260), the same direction as our own async protocol: every communication prompt we have tried makes the untrained model converge rather than spread out, and here the effect comes from the prompt itself, since the no-messaging control shows it too. Larger teams scale as independent sampling would: pass@16 0.984, clusters 1.15 / 1.30 / 1.51 for teams of 4 / 8 / 16. AIME25 (8k allowance): 53% of agents spend the full allowance; mean@1 0.432, pass@8 0.625, 1.33 clusters, in line with the other protocols' AIME rows.

Judge caveat for this section: the clustering judge's 40k context overflowed on the longest teams in the first pass (10% of teams of 8, 24% of teams of 16, 76% on AIME25), and the training code's fallback labels such a team "all distinct", which inflated clusters to 1.9 (teams of 8) and 4.9 (teams of 16). All s³ rows were re-clustered with each response truncated to 12k characters (6k for teams of 16) and a 64k judge context, which brings fallbacks to 0.1% or less everywhere; the earlier rows (independent, async) had under 1% fallbacks already. The AIME25 cluster counts of the *earlier* protocols (sections 1-7) were produced before this fix and are still inflated.

### s³ rows

| model | set | protocol | agents sending ≥1 msg | mean@1 | pass@N (±SE) | maj@N | judge clusters /N | set score | tokens | allowance spent |
|---|---|---|---|---|---|---|---|---|---|---|
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | independent | 0.00 | 0.849 | 0.948±0.008 | 0.921 | 1.55 | 0.279 | 1691 | 0.17 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | async messaging | 0.72 | 0.863 | 0.953±0.008 | 0.913 | 1.31 | 0.254 | 1512 | 0.12 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | async + opening claim | 0.97 | 0.852 | 0.960±0.008 | 0.922 | 1.37 | 0.261 | 1447 | 0.14 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | s3 swarm harness (teams of 8) | 0.07 | 0.891 | 0.961±0.008 | 0.943 | 1.30 | 0.260 | 1563 | 0.13 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | s3 prompt, messaging removed | 0.00 | 0.877 | 0.959±0.008 | 0.944 | 1.25 | 0.252 | 1641 | 0.14 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | s3 harness, teams of 4 | 0.07 | 0.883 | 0.953±0.009 | 0.931 | 1.15 | 0.251 | 1578 | 0.13 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | math_500 | s3 harness, teams of 16 | 0.06 | 0.897 | 0.984±0.006 | 0.948 | 1.51 | 0.266 | 1516 | 0.11 |
| Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean) | aime25 | s3 swarm harness (teams of 8) | 0.07 | 0.432 | 0.625±0.077 | 0.592 | 1.33 | 0.122 | 6790 | 0.53 |
