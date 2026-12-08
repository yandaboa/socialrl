# Diversity objectives for multi-agent RL with a message board: summary for an abstract

Numbers are from the write-ups in `s3_explore/` (`FAIR_RESULTS.md`, `MEAN_RESULTS.md`) and `s3_math/README.md`.

## Setup

Teams of four copies of a small LLM (Qwen3.5 base) solve a task while coordinating through a shared message board. We first
teach the communication protocol by supervised fine-tuning, then continue with multi-agent RL and compare team objectives, all
carrying the same token cost:

- **Normal MARL:** the team is rewarded if any member succeeds.
- **Diversity objective (polychromic):** average member success × number of distinct strategies that succeeded.
- **Average-reward ablation (maze only):** average member success, no diversity term.

## Maze exploration

Agents explore a tree maze and post which branch they take and which are exhausted. We train where solutions are plentiful and
test where most are removed.

- **Setting A:** training mazes have many exits and test mazes have one. Normal MARL collapses to one explorer or none
  (34% / 0% test success across two seeds, from 98% after fine-tuning). The diversity objective keeps the team spread out
  (87% / 76%).
- **Setting B:** each branch is gated by an arithmetic family of different difficulty. With the easy family's exits removed at
  test, the diversity objective reaches 100% / 99.5%, against 46% at the start and 70% / 0% for normal MARL. It learns all three
  families; normal MARL keeps at most one.
- **Ablation:** rewarding average success alone keeps every agent active, but the team converges on one path and fails the same
  tests (62% / 6% in setting B).

## Math reasoning

On competition-style problems, agents claim a solution method and report their answer. After 200 RL steps, on held-out problems:

- **Normal MARL** becomes shorter and more uniform: distinct methods among correct solutions fall from 1.5 to 1.1 per team,
  per-agent accuracy from 80% to 70%, and agents stop re-claiming methods (37% → 2%).
- **The diversity objective** holds or raises method diversity (1.5 → 1.9 by the training judge; 1.4 → 1.5 by an independent
  stronger judge) and raises accuracy from 79% to 88%, at about 3.5× the tokens.

## Takeaway

Rewarding only team success makes teams collapse onto one strategy; rewarding distinct successful strategies preserves
coordination and generalises when the trained-on strategy is unavailable.

## Caveats, so the abstract does not overclaim

- **Seeds:** every result is one or two seeds per arm.
- **Math is in-distribution only:** there is no out-of-distribution math test yet, so the generalisation claim rests on the maze.
- **Math diversity gain is modest:** part of the rise is the weak judge over-counting. The firm result there is the gap to
  normal MARL, not a rise above the starting point.
- **Setting A is preservation:** the diversity objective keeps what fine-tuning gave rather than improving on it. Setting B is
  where it adds capability.
