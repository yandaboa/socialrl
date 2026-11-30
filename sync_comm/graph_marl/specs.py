"""Maze specs for training and for the held-out evaluation splits (EXPERIMENT_SPEC.md sections 3 and 4).
Every trained population is evaluated on the same eval mazes (fixed seeds, disjoint from the training seeds)."""
VAL_SEED0 = 10_000_000

# ---- Experiment A: vanilla exploration. B=3, H=2, L=3 -> 9 terminals, 8 moves to a terminal, budget 10 moves. ----
A_BASE = dict(B=3, H=2, L=3, extra_moves=2, tokens=1024, turn_tokens=96)
A_TRAIN = {"sparse": dict(exits=1), "medium": dict(exits=3), "dense": dict(exits=6), "full": dict(exits="all")}     # exit density 1/9, 3/9, 6/9, 9/9
A_VAL = {
    "d1": dict(exits=1),                 # OOD-Sparse (primary); ID for the sparse population
    "d3": dict(exits=3), "d6": dict(exits=6), "d9": dict(exits="all"),           # ID for the medium / dense / full populations
    "depth3": dict(H=3, exits=3, tokens=1536),         # OOD-Depth: 27 terminals at the same 1/9 density, budget scales with depth (14 moves)
    "b4": dict(B=4, exits=2),            # OOD-Topology: 16 terminals, density 1/8
    "b2": dict(B=2, exits=1),            # OOD-Topology: 4 terminals, a team of 4 can cover all of them
    "irregular": dict(irregular=[2, 3, 4], exits=1),   # OOD-Topology: every junction has its own branching factor
}

# ---- Experiment B: math-gated exploration. One locked door per corridor (2 per path); 3 spare moves for wrong answers. ----
B_BASE = dict(B=3, H=2, L=3, extra_moves=3, tokens=3072, turn_tokens=320, exits="all", math=dict(level="train", gates=1))
B_TRAIN = {"full": dict(), "sparse": dict(exits=1), "medium": dict(exits=3), "dense": dict(exits=6)}
B_VAL = {
    "id": dict(),                                                    # all exits open, fresh problems
    "easy_blocked": dict(block_families=["add"]),                    # OOD-Easy-Blocked: no exit under the easiest family
    "sparse": dict(exits=1),                                         # OOD-Sparse
    "difficulty": dict(math=dict(level="ood", gates=1)),             # OOD-Difficulty: held-out, larger operands
    "compositional": dict(math=dict(level="train", gates=1, compositional=True)),   # second door of a path is from another family
    "force_add": dict(root_B=1, math=dict(level="train", gates=1, families=["add"])),      # forced-branch capability evals
    "force_mul": dict(root_B=1, math=dict(level="train", gates=1, families=["mul"])),
    "force_mod": dict(root_B=1, math=dict(level="train", gates=1, families=["mod"])),
}
EXPERIMENTS = {"A": (A_BASE, A_TRAIN, A_VAL), "B": (B_BASE, B_TRAIN, B_VAL)}


def merge(base, over, think=False, math_params=None):
    s = {**base, **over}
    if base.get("math") and "math" in over:
        s["math"] = {**base["math"], **over["math"]}
    if s.get("math") and math_params:
        s["math"] = {**s["math"], "params": math_params}
    if think:           # thinking mode writes a reasoning block every turn: larger per-turn and per-episode token budgets
        s["turn_tokens"] = max(int(s["turn_tokens"]), 512)
        s["tokens"] = int(s["tokens"]) * 4
    return s


def train_spec(exp, setting, seed, **kw):
    base, train, _ = EXPERIMENTS[exp]
    return {**merge(base, train[setting], **kw), "seed": int(seed)}


def val_specs(exp, n_per_split, **kw):
    """[(split name, spec)] with fixed held-out seeds."""
    base, _, val = EXPERIMENTS[exp]
    return [(name, {**merge(base, over, **kw), "seed": VAL_SEED0 + 100_000 * j + i}) for j, (name, over) in enumerate(val.items()) for i in range(n_per_split)]
