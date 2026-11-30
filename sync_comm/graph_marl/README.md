# graph_marl: maze toy task for diverse multi-agent RL

Infrastructure for the experiment in `EXPERIMENT_SPEC.md`: does rewarding diversity among *successful* trajectories during
training improve a team's success under distribution shift, even when diversity is worth nothing on the training tasks?

A team of 4 agents (one shared Qwen3-1.7B policy) explores a tree-shaped maze. Each agent has its own copy of the same maze
and enough moves to reach exactly one dead end. Some dead ends are exits. With every dead end an exit (training at full
density), a team that sends all four agents down the same path scores as well as one that spreads out; with one exit
(the sparse eval), only the team that spreads out has a good chance.

## Files

| File | What it does |
|---|---|
| `graph_env.py` | The mazes. `Maze(spec)` builds the tree, random room numbers, exits and (Experiment B) locked doors with arithmetic challenges; `Walker` is one agent's state; `team_metrics` computes success, coverage and diversity. Pure Python. |
| `harness.py` | Lock-step team rollout: prompts, tool schemas (`look`, `move`, `submit_answer`, `message`, `read_messages`), tool-call parsing, token sequences and the mask of policy-generated tokens. Model-agnostic. |
| `objectives.py` | The four training objectives and the team-relative GRPO advantage. |
| `graph_agent_loop.py` | verl 0.9.1 agent loop: groups verl's samples into teams, runs the harness, returns per-agent advantages, logs every team. |
| `specs.py` | Maze settings for training (exit-density sweep) and for every held-out eval split of Experiments A and B. |
| `prep_graph_data.py`, `run_graph.sh` | Dataset rows (one row = one maze spec) and the trainer launcher. |
| `ops/` | On the pod: `start.sh` (run + watchdog), `launch.sh`, `watchdog.sh` (restart on crash, stop for good on NaN), `stop.sh`, `kill.sh`. On this PC: `pull_runs.sh`, `sync_loop.sh` (copy results every 10 min), `kill_pod.sh` (terminate the pod at a set time after a last pull). |
| `status.py` | One-screen status / JSON curves of a run from its team logs. |
| `scripted.py` | Scripted reference policies with no model: random, non-redundant assignment, all-same. |
| `eval_standalone.py` | Run any model behind a plain vLLM server on the eval mazes (pretrained baselines, harness tests). |
| `math_standalone.py`, `math_calibrate.sh` | Experiment B: arithmetic accuracy as plain questions; forced-branch completion over a grid of operand ranges. |
| `test_graph.py` | Unit tests for the environment, objectives, scripted references and the harness (`python test_graph.py`). |

## The task

- **Maze:** branching factor B, depth H, corridors of L rooms between junctions. Default B=3, H=2, L=3: 49 rooms, 9 dead ends,
  8 moves from the start to a dead end.
- **Budgets:** 10 moves (8 + 2 spare), so one dead end and not a second. Turns are capped at 2 × moves + 4, so a `look` before
  every move still fits. Generated tokens are capped per turn and per episode.
- **Observations:** `Room 482 (corridor). Adjacent rooms: 117 (you came from there), 903. Moves left: 7.` Room numbers are random per
  episode. Adjacent rooms are listed in ascending number order, the same for every agent, so a team can in principle agree on
  "agent k takes the k-th listed room" without talking. Exit status is visible only inside a dead end.
- **Agent identity:** the system prompt says "You are agent_k in a team of N". It states the facts of the task and nothing about
  how the team is scored, so the prompt is identical across objectives.
- **Communication:** off by default (`COMM=1` adds `message` / `read_messages`; messages sent in a round arrive at the end of it).
- **Experiment B:** each root branch belongs to one family (addition/subtraction, multiplication, modular arithmetic), announced
  at the start room and reshuffled every episode. Each corridor has one locked door; the agent must answer its challenge with
  `submit_answer` to go deeper, and a wrong answer costs a move.

## Objectives (`OBJECTIVE=`)

A training group is 8 teams of 4 agents on the same maze. Each team gets a score, and every token of every member gets the
advantage (score − group mean) / (group std + 1e-8).

| Name | Team score |
|---|---|
| `ind` | individual success; advantages are computed per agent over all 32 agents of the group |
| `team` | 1 if any agent reached an exit |
| `poly` | mean agent success × share of distinct dead ends the team visited |
| `div` | (1 − λ) × team success + λ × (distinct strategies completed successfully) / min(N, S), λ = `LAMBDA` (0.5) |

A strategy is a dead end in Experiment A (`STRATEGY=terminal`, or `branch`) and an arithmetic family in Experiment B (`family`).

## Eval splits

Every run is evaluated on the same held-out mazes (64 per split by default, one team each, sampled at temperature 1).

- **Experiment A:** `d1` (one exit: OOD-Sparse, the primary eval), `d3`, `d6`, `d9` (ID for the medium / dense / full populations),
  `depth3` (27 dead ends, 14 moves), `b4`, `b2`, `irregular` (other branching factors).
- **Experiment B:** `id`, `easy_blocked` (no exit under addition), `sparse`, `difficulty` (larger operands), `compositional`
  (second door from another family), `force_add` / `force_mul` / `force_mod` (single-branch capability evals).

## Running

```bash
# on the pod; one run per GPU
bash ops/start.sh A_full_div_s1 200 "EXP=A SETTING=full OBJECTIVE=div GPUS=0 NGPU=1 LR=2e-6 DATA_SEED=1"
python3 status.py /workspace/ckpt/A_full_div_s1 --splits d1,d9
bash ops/kill.sh A_full_div_s1
# on this PC
bash ops/pull_runs.sh           # copies logs, team records and sample transcripts to sync_comm/results/graph_marl/
python3 scripted.py A           # reference numbers for random / assigned / all-same teams
```

Pod setup (venv, verl patches, model download) is the same as for the s³ runs; the exact package list is in
`sync_comm/results/pod_sync/mi355x-4_misc/venv_pip_freeze.txt`.

## Things that bit us (Nov 30 2026)

- **Attention backend:** with `ROCM_AITER_UNIFIED_ATTN` (the Qwen3.5 runs' setting) Qwen3-1.7B returned garbage for about 40% of
  turns once ~250 agents were generating at once. It was clean at 128 agents and clean with the default backend at any load.
  `run_graph.sh` no longer sets a backend.
- **Token batch sizes:** logits are tokens × 152k vocabulary, so 131k-token log-prob batches needed an 80 GB softmax. Defaults are
  now 16k tokens for both the update and the log-prob pass (32k still ran out of memory in the math maze next to another process).
- **Pinning a run to one GPU:** set `GPUS=g NGPU=1`. The launcher then turns off Ray's "noset visible devices" mode, otherwise
  verl selects a device ordinal that does not exist.
- **Several runs on one pod share a weight-sync socket:** verl names the socket after the Ray job ID, which is the same for every
  independently started run, so two runs syncing at the same moment can read each other's message. One run stalled with
  `KeyError: 'name'`. `verl_s3/patches/13_zmq_run_tag.py` plus `VERL_ZMQ_TAG` (set by `ops/launch.sh`) make the socket unique per run.
  To check a run was never fed another run's weights, look at `training/rollout_probs_diff_mean` in `train.log`: it stays near 0.001.
- **Stray tokens after the tool call:** under RL the policy sometimes emits a few junk tokens between the JSON and `</tool_call>`. The
  parser is lenient by default (first JSON object after `<tool_call>` counts); `PARSE=strict` restores the strict one.
- **Pretrained look-loops:** the pretrained model called `look` before every move and, in the math maze, looped on `look` at the
  start. The prompt now says a move returns the room description, and a repeated `look` returns a one-line nudge.
