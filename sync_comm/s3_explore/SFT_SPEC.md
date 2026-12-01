# s³ graph-exploration SFT replication specification

Prepared November 30, 2026. Scope: build the supervised initialization and evaluate coordination before considering diverse RL.

## 1. Evidence, scope, and corrections

The exact [paper PDF](https://arxiv.org/pdf/2611.08615) and [Hugging Face blog](https://huggingface.co/blog/training-swarms) were reopened successfully. Relevant paper locations are Appendices F–I, L, and M. The referenced chat was retrieved; its available history contains inference discussion but no completed detailed SFT specification. This document reconstructs the requested specification from the sources and explicitly marks engineering choices.

**Reported** means stated in a verified source. **Proposed** means an implementation choice in this document. Proposed details make the reproduction executable in principle; they do not establish bitwise equivalence to the authors’ unreleased artifacts.

Corrections to carry forward:

- Treat the SFT settings in the reported configuration below as source facts. Do not substitute guessed epochs, learning rates, or LoRA settings and call them the paper’s recipe.
- A packed training sequence, an agent history, and an accepted team episode are different units. Do not interpret the packed batch as eight episodes.
- Near-zero inference queue waiting does not establish synchronized branch decisions. The earlier chat’s suggestion that faster inference might impair exploration was a hypothesis, not a reported finding or a reason to add contention.
- “Emergent coordination” needs qualification here: successful imitation can exhibit coordination, but demonstrations already contain a communication policy. Measure learned use of information and generalization; do not claim spontaneous invention of that policy.
- Offline scripted demonstrations here are a different experiment from the information-aggregation online-SFT control. Keep their data and training procedures separate.

## 2. Reported replication anchors

The following compact ledger and YAML summarize the paper-dependent anchors; subsequent sections specify proposed implementation mechanics. [Paper, Appendices F–I, L–M](https://arxiv.org/pdf/2611.08615).

| Component | Reported anchor |
|---|---|
| Geometry | Loop-free; b=3,c=10; SFT depth=2:121 rooms,9 leaves,20 shortest-path moves; evaluation depth=3:391,27,30. |
| Ordering | Shuffle doors once; identical across agents/visits. Random room labels; uniform exit leaf. |
| Expert | Online private-observation DFS; random asynchronous order; broadcast claims/reports; read unread messages; avoid claimed/exhausted branches; retreat on exhaustion reports. |
| Data | Successful episodes; 512 train,16 validation; per-agent histories; solo uses matched trees/seeds and four independent explorers. |
| Filters | Supervised tokens≤8193/agent; history≤32768. |
| Serialization | Qwen3 thinking; supervise own reasoning/actions only. |
| Harness | Private positions; move/look/message/read_messages/check_notifications; reads≤16 messages; unread-count notifications at request boundaries; idle wakes on arrival; exit ends episode. |
| Inference | Work=8192; unused final reserve=1; request≤1024; evaluation temperature=0.7. |
| Pools | Train/dev/evaluation trees=1024/32/32; disjoint seeds. |

```yaml
# Reported SFT settings: Appendix L; model: Appendix I.
reported:
  model: Qwen/Qwen3-1.7B
  thinking: true
  updates: 50
  packed_sequences_per_update: 8
  max_sequence_tokens: 32768
  optimizer: AdamW
  learning_rate: 1.0e-5
  weight_decay: 0.0
```

## 3. Proposed environment implementation

Use an immutable graph object for the map and a separate mutable position for every explorer. The environment service may know the graph; the expert and policy must receive only observations. Give the expert no reference to adjacency tables, exit coordinates, generator state, shortest paths, or other agents’ positions.

Implement the geometry parameters from the ledger by extending each branching edge into a corridor of newly allocated rooms. Its endpoint becomes the next junction or terminal leaf. Do not add a second junction room after allocating the corridor endpoint. Assert the resulting room and leaf counts against the ledger: this catches the most likely corridor off-by-one error.

Persist an ordered neighbor list in every room record. The observation renderer must preserve that list, including the back door. Do not sort it by identifier, shuffle it on `look`, or shuffle it separately for each agent. A branch choice is among forward doors after accounting for the arrival edge; it is not necessarily the first raw entry in the observation.

Proposed observation schema:

```json
{"room":"R7042","doors":["R1836","R9205"],"exit":false,"arrived_from":"R1836"}
```

Use unique fixed-width opaque room IDs, with collisions rejected. Keep label generation independent of exit selection. Mark dead ends explicitly in an additional observation field or notice. At the start, `arrived_from` is null. A move to a non-neighbor returns an error without changing position; record this behavior in the environment version.

Construct and freeze split manifests before generating demonstrations. Keep the shallow held-out diagnostic set and deeper generalization set separate. Never use held-out outcomes to select a checkpoint. Record map hash, seed, exit, ordered adjacency, and split in evaluator-only artifacts.

## 4. Proposed online DFS expert and broadcast protocol

Maintain these local structures per explorer:

- A DFS stack containing the observed route, parent edges, and forward doors still eligible for exploration.
- Locally visited rooms and completed directed branches.
- Teammate claims indexed by `(junction, onward_neighbor)`.
- Exhaustion reports, including sender and whether support came from local inspection or received reports.
- A private mailbox cursor and the event IDs of observations actually read.

A claim is an intention, not evidence that a branch contains no exit. An exhausted report is stronger evidence and must preserve provenance. Do not expose structured shared expert state alongside messages: an agent must learn peer information through the rendered inbox text.

Proposed decision loop:

```text
on an explorer activation:
    if there is an unread notification:
        emit read_messages()
        parse returned text into local claims/reports
        yield
    if a newly read exhaustion report covers the current subtree:
        emit a short explanation and take one backtracking move
        yield
    if an eligible forward door exists:
        prefer a door without a peer claim
        if this is a branch entry and no claim has been sent for it:
            broadcast the intended branch; remember pending entry
        else:
            move through the selected door
        yield
    if the current branch is completely accounted for:
        broadcast an exhaustion report with its evidence provenance
        backtrack on a later activation
    otherwise:
        become idle
```

Each tool call is a separate event. A claim must not atomically reserve a branch or force other agents to observe it before moving. After sending, allow an intervening read to invalidate the pending move.

Proposed message wording, not verbatim paper templates:

```text
Claim: I will explore the door from R7042 to R9205.
Report: R7042 -> R9205 is exhausted. I inspected its remaining doors myself.
Report: R7042 -> R9205 is exhausted using my search and agent_23's report.
```

For equal choices, use the stable observation order as the proposed tie-break. If every available branch is claimed, prefer an unexhausted branch instead of declaring the search complete. The paper does not fully specify claim expiry, conflict resolution, tie-breaks, or exact pseudocode; log these choices as reproduction assumptions. Do not introduce agent-ID modulo branch assignment or privileged graph-aware routing.

Track reasoning lines as short explanations of observable decisions. Do not generate synthetic long chains of thought to inflate the dataset. A report must not assert personal inspection of rooms the reporting agent never visited.

## 5. Proposed asynchronous scheduler and termination

For demonstration generation, use a discrete-event scheduler with a seeded random selection among runnable explorers. One selection advances one decision/tool event. This is reproducible and avoids depending on machine speed. It is a proposed realization of the reported random order, not a claim about the original sampling distribution.

For learned-policy evaluation, use genuine concurrent inference requests and the reported request cap. Preserve exact continuation prefixes when a generation spans requests. Do not insert a fresh assistant turn merely because a chunk ended. Buffer incomplete tool syntax until it is complete; never execute partial calls.

Create a fresh mailbox per episode. Sending enqueues a message for the intended recipients and returns without waiting for replies. Notifications expose counts, not message bodies. Reading consumes unread messages in proposed FIFO order. If the inbox remains nonempty after a read, keep its unread status accurate. Distinguish sending, delivering, notifying, and reading in the event log.

An episode state machine should distinguish:

1. **Success:** a completed legal move reaches the exit. Freeze the episode and cancel outstanding work; exclude tokens generated after the authoritative termination event.
2. **Budget/context completion:** an explorer has exhausted its generation allowance or cannot safely extend its history. Other runnable explorers may continue.
3. **Quiescence:** all explorers are idle or finished and no pending delivery/tool operation can wake one. End unsuccessfully.
4. **Infrastructure failure:** a request fails or corrupts state. Record separately and regenerate demonstrations; do not silently label it a task failure.

Do not add the number-sorting final-answer phase to exploration. A prose exit claim cannot replace physical traversal. Use a watchdog only for broken runs; mark watchdog-triggered termination as infrastructure failure instead of adding a hidden exploration move cap.

Keep per-agent generation seeds independent of request completion order. Do not deliberately slow inference for the primary reproduction. Optional start-stagger, round-robin, and communication-barrier experiments belong in separately labeled scheduling ablations.

## 6. Proposed dataset construction and acceptance accounting

Generate candidate episodes from the frozen shallow training pool. Replay each candidate through the same environment and mailbox implementation used by evaluation. Apply the reported success and token/context filters to the whole team; do not rescue an over-limit episode by trimming one history or dropping its longest agent.

Preserve all participating private histories, including those of agents that did not reach the exit. With all four histories retained, the reported accepted episode counts imply 2,048 training histories and 64 validation histories. These are arithmetic consequences, not additional accepted episodes. Maintain separate counts for candidate episodes, accepted episodes, unique trees, histories, and packed sequences.

The published text does not provide a full acceptance sampler or retry policy. Proposed rule: try candidates in a seeded manifest order until the accepted target is reached; persist every rejection reason. Do not assume the accepted sample is uniform over trees. Detect duplicate trees and disclose any repeats rather than quietly equating episode count with unique-map count.

For solo data, regenerate trajectories with messaging absent; do not strip message tokens from social trajectories. Match tree IDs and seed manifests while keeping agent policies independent. Proposed conservative rule: apply the same per-history length filters, document whether success is checked at four-explorer population level, and disclose any unmatched replacements. The exact solo rejection/replacement procedure remains an implementation assumption.

A proposed raw record contains `episode_id`, split, map hash, environment version, scheduler seed, explorer seed/name, ordered private events, termination reason, token counts, and acceptance decision. Keep hidden graph data outside the model-facing record.

## 7. Proposed Qwen3 formatting and loss-mask implementation

Pin the base-model revision and tokenizer revision. Render with that tokenizer's native chat template and tool serialization, with thinking enabled. Inspect the rendered token stream before training. Avoid inventing special-token spellings or assuming a generic conversation collator handles tool calls correctly.

Keep the agent's earlier reasoning in its subsequent context. Some chat renderers omit historical reasoning or handle it differently from final content; explicitly test the chosen tokenizer/template path. The model-facing history should preserve which text is private assistant reasoning, which text is an action, and which text is an external result.

Build an ownership mask from raw events, then align it to token offsets:

| Token span | Proposed labels |
|---|---|
| System instructions, user task, tool schemas | Ignore (`-100`) |
| Environment observation or tool acknowledgement | Ignore |
| Inbox content, sender metadata, notification | Ignore |
| This explorer's reasoning and serialized actions | Token ID |
| Padding and separators between packed examples | Ignore |

The same words can be supervised in the sender's history and ignored in the recipient's history. Role-only masking is insufficient if a renderer places received content inside an assistant-looking continuation. Ownership must survive serialization: supervise assistant closing tokens needed to learn valid turn/tool termination; ignore prompt headers. This exact delimiter policy is not specified by the paper. Count every supervised boundary token consistently when applying dataset filters, and store both semantic-content and actual-label counts so the difference is auditable.

For packing, concatenate complete examples with explicit segment metadata. Proposed attention policy: block attention across examples and reset positions per segment. Ensure labels never train prediction across an episode boundary. Never truncate the end of an example simply to fill a pack; leave padding instead. Confirm that the trainer's packing implementation honors these rules rather than trusting a flag name.

## 8. Proposed optimizer defaults and complete YAML example

The reported block above is the source of the SFT constants. The settings below complete the engineering plan. They are not a ready-made TRL command-line schema; an implementation should validate them against its own configuration loader.

Do not import RL optimizer settings merely because Appendix I lists them. Appendix L does not fully resolve SFT warm-up, scheduler, Adam moments, epsilon, clipping, packing algorithm, precision, or distributed accumulation details. Use the following explicit defaults and save them with the checkpoint.

```yaml
spec_version: 1
inherits: reported  # Resolve the reported block in section 2.
proposed:
  objective: offline_supervised_cross_entropy
  parameter_update: full_finetune
  precision: bf16
  optimizer_state_precision: fp32
  adam_betas: [0.9, 0.999]
  adam_epsilon: 1.0e-8
  scheduler: constant
  warmup_updates: 0
  max_grad_norm: 1.0
  loss_reduction: mean_over_supervised_tokens
  effective_batch_unit: packed_sequence
  microbatch_sequences_per_device: 1
  gradient_accumulation: derive_from_world_size_and_reported_batch
  packing:
    preserve_complete_histories: true
    isolate_attention_between_histories: true
    reset_positions_between_histories: true
    supervise_cross_history_boundaries: false
  data:
    social_and_solo_separate: true
    scheduler: seeded_random_runnable_event
    tie_break: fixed_observed_door_order
    reject_over_limit_team: true
    truncate_to_accept: false
  evaluation:
    primary_team_size: 4
    seeds: [4101, 4102, 4103, 4104, 4105, 4106]
    save_native_histories: true
    scheduling_ablation: disabled
  checkpoints:
    save_updates: [0, 10, 25, 50]
    primary: final_reported_update
    record_model_and_tokenizer_revisions: true
```

Choose accumulation so each optimizer update consumes the reported global number of packed sequences, not that number per GPU. Keep the number of optimizer updates fixed instead of substituting an epoch count. Report supervised tokens per update as well as pack occupancy: equal numbers of context tokens do not imply equal supervised-token exposure.

## 9. Validation and evidence of coordination

Before spending a training run, verify:

- Geometry counts, reachable leaves, legal backtracking, immutable door ordering, and ID/exit independence.
- No expert access to hidden topology; replay every observation from logged legal moves.
- Mailbox isolation between episodes, correct unread state, and no implicit read on send.
- Claim-before-entry consistency and exhaustion provenance; injected peer reports should change only what the recipient has actually read.
- Exact token-label alignment, zero loss on received content, retained historical reasoning, and safe packed boundaries.
- Accepted counts and rejection reasons, including actual tokenizer-based context lengths.

After SFT, evaluate the base model, social SFT model with messages, the same social model with communication disabled, and an independently trained solo SFT model evaluated as best-of-four. Use matched maps, seeds, token allowances, and termination accounting. Evaluate shallow held-out performance first, then deeper transfer without retuning on the final test set.

Proposed primary measurements: team success, invalid-call rate, total generated tokens, unique rooms visited, duplicated branch claims, and whether a read arrived before a branch commitment. Report overlap as an explicitly defined metric; separate unavoidable shared corridors from repeated terminal-subtree work. Save representative traces showing an agent reading a claim and changing its choice, or reading a checked exhaustion report and backtracking.

Message count alone cannot establish coordination. A persuasive result combines functional tool use, truthful reports, demonstrable response to received information, and a benefit under the matched communication ablation. If the ablation removes prompt text/tools, disclose that it changes more than message delivery. A second proposed control can preserve the interface while dropping deliveries.

For scheduling diagnostics, log request queue time, generation time, notification delay, read delay, and per-agent progress. Compare scheduling variants only after the primary pipeline works; use the same checkpoint and map seeds. Do not interpret scheduler-created division of labor as a newly learned policy.

## 10. Hugging Face TRL reproduction and checkpoints

The [HF blog](https://huggingface.co/blog/training-swarms) covers information aggregation, not this graph SFT pipeline. Its recorded run reports 81.25% held-out success at update 75; the smaller walkthrough reports 60.9% at update 50. Those are different runs, not graph-exploration reproduction results. The walkthrough saves weights to the user's own bucket; a preserved checkpoint is not automatically a public model download. The blog also warns that the two codebases differ in prompt details.

Useful links:

- [TRL aggregation example directory](https://github.com/huggingface/trl/tree/main/examples/async_grpo_s3_aggregation)
- [Merged PR #8424](https://github.com/huggingface/trl/pull/8424)
- [PR implementation diff](https://github.com/huggingface/trl/pull/8424/files)
- [HF training walkthrough](https://huggingface.co/blog/training-swarms)

The PR was verified as merged on November 24, 2026. It describes a whole-team rollout with a custom asynchronous loop and a trainer that preserves team-level weighting. Its harness and evaluation code are useful adaptation starting points, not a released graph expert or SFT dataset. [TRL PR](https://github.com/huggingface/trl/pull/8424).

Access caveat: the repository directory itself returned a fetch/cache error during verification; the PR and blog were accessible. Individual files were not audited in this pass. Pin and inspect a concrete commit before borrowing scheduling or serialization behavior.

No publicly downloadable original graph-SFT checkpoint or demonstration dataset was verified from the checked sources. This is an availability limitation of this verification, not proof that none exists anywhere. Do not substitute Qwen3-0.6B aggregation weights for Qwen3-1.7B graph weights. If an author release is later found, verify task, base revision, training stage, tokenizer, and license before using it as a replication anchor.

## 11. Implementation order and completion criteria

1. Freeze environment, split, tokenizer, and tool-schema versions; validate geometry and ordering.
2. Implement the private mailbox and event log; validate scheduling and termination.
3. Implement the observable-state expert; inspect hand-replayed examples before bulk generation.
4. Generate and audit matched social/solo candidate manifests and accepted datasets.
5. Validate chat rendering, labels, and packed attention; inspect at least one complete sender/recipient pair.
6. Train separate social and solo initializations using the reported SFT constants and documented proposed defaults.
7. Evaluate the fixed final checkpoint with communication controls and deeper transfer; publish traces and uncertainty alongside metrics.

The immediate milestone is a reproducible supervised checkpoint whose traces show useful information exchange and whose communication controls establish whether that exchange changes exploration. Diverse RL, new reward functions, and learned diversity mechanisms remain subsequent work.
