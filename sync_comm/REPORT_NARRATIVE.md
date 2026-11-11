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

{{TABLE_MATH}}

### AIME25

{{TABLE_AIME}}

### DeepSeek audit aggregates (4 sampled teams per run)

{{TABLE_AUDIT}}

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

{{TABLE_S3}}
