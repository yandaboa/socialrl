# s3_explore: supervised initialization for decentralized exploration (s³ replication)

Implements `SFT_SPEC.md` (the request, verbatim): build the scripted-demonstration SFT stage of the s³ paper's decentralized
exploration task (arXiv 2611.08615, Appendices F–I, L, M) and measure whether the fine-tuned teams use what they read.
Results are in `RESULTS.md`; the dataset audit is in `data/demos/AUDIT.md`.

Four explorers (one shared Qwen3-1.7B policy, thinking on) search the same tree of rooms for one exit, each from its own
private position. They can broadcast or direct-message each other; a message is only known to a teammate once that teammate
calls `read_messages`. The first explorer to walk into the exit ends the episode for everyone.

## Files

| File | What it does |
|---|---|
| `tree_env.py` | The search trees (b=3, c=10; depth 2 = 121 rooms / 9 dead ends, depth 3 = 391 / 27), observations, moves, frozen split pools. |
| `mailbox.py` | Per-episode message board: send, deliver, unread counts, notifications, reads of up to 16 messages, event log; delivery-drop switch. |
| `prompts.py` | System prompt parts and tool schemas, marked VERBATIM (from the paper) or PROPOSED; the two message templates. |
| `expert.py` | The scripted depth-first explorer. Sees only the text of its own tool outputs. |
| `episode.py` | `World` (environment side), `History` (token-exact private history + mask of own tokens), `run_scripted` (seeded discrete-event runner for demonstrations), `run_model` (concurrent runner for a served policy). |
| `gen_demos.py` | Freezes the split manifests and builds the team and solo demonstration sets with acceptance accounting. |
| `audit.py` | Dataset audit: counts, behaviour of the scripted teams, label check over every history, one marked sender/recipient pair. |
| `sft_data.py`, `sft_train.py` | Label masks, packing, and the trainer. |
| `eval_explore.py`, `metrics.py` | Held-out evaluation against a vLLM server, and the success / token / coordination metrics. |
| `report.py`, `traces.py` | Tables and figures from pulled results; representative traces (an explorer reading a claim and going elsewhere, or reading a report and backing out). |
| `test_explore.py` | The spec's pre-training checks (13 tests; `python test_explore.py --tokenizer DIR`). |
| `ops/` | Pod: `pod_setup.sh`, `pipeline.sh` (both SFT runs, then the evaluations the spec lists), `extras.sh` (first-listed tie-break variant, intermediate checkpoints), `serve.sh`, `eval_queue.sh`. Local: `pull.sh`, `pull_models.sh`, `verify.py`, `finish.sh` (pull, verify, then terminate). |

## What is reported and what is proposed

**From the paper (used as given):** geometry and split sizes (Table 3); door order shuffled once per room and shared by all
agents; observation JSON; tool names and descriptions (Table 2); the collaboration prompt, task rules, solo line, allowance line
and harness rules (Appendix G); notification JSON; reads of up to 16 messages; idle = a response without a tool call, woken by
an arrival; the exit ends the episode; requests of at most 1,024 tokens; 8,192 work tokens per explorer and a 32,768-token
context; evaluation at temperature 0.7 on 32 held-out trees with six seeds; names drawn from agent_1..agent_64; the two message
templates; 512 + 16 accepted episodes with the 8,193-token and 32,768-token filters; SFT with 50 updates of 8 packed sequences
of up to 32,768 tokens, AdamW, learning rate 1e-5, no weight decay.

**Proposed here (the paper does not specify them):**

| Choice | What this code does |
|---|---|
| Elided prompt text | The paper cuts three passages with "[...]"; they are left out. |
| Name line, first user turn, parameter descriptions | Short neutral wording (`prompts.py`). |
| Dead-end notice, error text, read / send acknowledgements | JSON objects (`tree_env.py`, `mailbox.py`, `episode.py`). |
| Room labels | `R` + 4 random digits, unique per tree. |
| Tie-break between equally good doors | Uniform random from the explorer's own seed. **This departs from the spec's proposal (first listed door).** The paper's numbers imply random choice: 40% of the first four claims duplicate a teammate's (four uniform picks from three doors give 40%), and solo-trained agents split 36/32/32 over the first fork. With first-listed tie-breaks every solo demonstration would start through the same door. `--tie-break first` restores the spec's rule. |
| Conflict after a claim | An explorer that reads a teammate's claim on its own door switches once to an unclaimed open door, if there is one. |
| All open doors claimed | Join a claimed, unexhausted branch (the spec's rule); back out if it is reported exhausted. |
| Report provenance | Three endings: own inspection (the paper's sentence), own plus named teammates' reports, or named teammates' reports only. |
| Reasoning lines | One short line per response ("One onward door.", "Backtrack toward R1203."); the backing-out line is the paper's. |
| Scheduler for demonstrations | Seeded uniform choice among runnable explorers; one choice = one response and its tool result. Every explorer's first response is made before any notification, as in the real system where all first requests start together. |
| Validation set | 16 further accepted episodes from the depth-2 training pool, on trees disjoint from the 512. |
| Solo data | Same trees, names and explorer seeds, regenerated without messaging; each explorer searches until it finds the exit itself. Filter per history (none were dropped). |
| Supervised tokens | The explorer's reasoning and tool call plus the `<|im_end|>` that closes each of its responses; that closing token is counted against the 8,193 limit. |
| Packing | A pack is a set of whole histories totalling at most 32,768 tokens. Each history is run as its own sequence, which is identical to one packed sequence with attention blocked between histories and positions restarted, and needs no trust in a packing flag. |
| Optimizer details | Full fine-tune, constant learning rate, no warm-up, betas (0.9, 0.999), eps 1e-8, clip 1.0, mean loss over the update's supervised tokens, BF16 forward/backward with FP32 parameters and optimizer state. |
| Mid-response interruption | If a 1,024-token piece ends mid-response with a notification pending, the turn is closed, the notification is appended as a tool output and a new turn starts. |
| Inference precision | BF16 weights and KV cache (the paper used FP8 for inference). |

**Not reproduced:** the paper's unreleased demonstration set, exact expert pseudocode and elided prompt passages. Results here
are a reconstruction, not a bitwise replication.

## Units

- A **team episode** is one tree attempted by four explorers; it yields four **histories** (one training example each).
- A **packed sequence** holds several whole histories (about five team histories or three solo histories).
- One **update** uses 8 packed sequences in total, about 40 team histories.

## Evaluation conditions

| Condition | Prompt and tools | Delivery | Success |
|---|---|---|---|
| `comm` | Collaboration prompt, teammates, all five tools | Yes | Any explorer reaches the exit |
| `nocomm` | Messaging text and tools removed (the paper's control; changes the prompt as well) | n/a | Any of the N independent explorers reaches the exit |
| `drop` | Same as `comm` | No message ever arrives | Any explorer reaches the exit |

All conditions use the same trees, seeds, per-explorer allowance and termination rule (the episode stops at the first exit).
Infrastructure failures are rerun and reported separately.

## Running

```bash
# local (CPU): checks, data, audit
python test_explore.py --tokenizer MODEL_DIR
python gen_demos.py --tokenizer MODEL_DIR --out data
python audit.py --tokenizer MODEL_DIR
# on a 2-GPU pod (stock vLLM ROCm image; nothing to install)
bash ops/pod_setup.sh                                   # model download, tests, regenerate data and compare hashes with the local copy
setsid nohup bash ops/pipeline.sh > /workspace/s3x/pipeline.log 2>&1 &
# local
H=mi355x-s3x ID=<pod id> bash ops/finish.sh             # pull, verify, terminate
python report.py
```

## Cost of evaluation

SFT is cheap: 50 updates take about 10 minutes on one MI355X (38-44 GB). Evaluation is the expensive part. Every generated token
attends over the explorer's whole history, so decoding speed falls as histories grow: about 2,300 tokens/s per GPU at depth 2
(histories of about 5k tokens) and 800-1,300 tokens/s at depth 3 (10-30k tokens), with 96 explorers in flight. One depth-3
condition (192 team attempts) takes 35-55 minutes on one GPU; a depth-2 condition takes 7-11 minutes (the base model takes about
20 minutes at either depth). The paper served this task with FP8 weights and an FP8 key-value cache on six GPUs; this code
serves BF16.
