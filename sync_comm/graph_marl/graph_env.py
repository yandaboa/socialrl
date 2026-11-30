"""Tree-maze environments for the diverse-MARL toy task (EXPERIMENT_SPEC.md).

Experiment A (vanilla): a tree with branching factor B and depth H; successive junctions are joined by corridors of L rooms.
Some of the B^H terminal rooms (dead ends) are exits. An agent starts at the root with a move budget that reaches one
terminal but not a second one, and gets reward 1 if it reaches an exit.

Experiment B (math-gated): every root branch belongs to one arithmetic family (add / mul / mod). Corridor rooms on a path hold
locked doors; the agent must answer the door's challenge (submit_answer) before it can go deeper. A wrong answer costs a move.

Everything is generated from a spec dict (JSON-serialisable, stored in the dataset row) and is deterministic given spec["seed"].
Room ids are random per episode. Every agent of a team (and every team of a training group) gets its own Walker on the same Maze.
No model, tokenizer or trainer code in this file."""
import random
import re

FAMILIES = ("add", "mul", "mod")
FAMILY_NAME = {"add": "addition/subtraction", "mul": "multiplication", "mod": "modular arithmetic"}
# Operand ranges per family. "train" is used for training and ID evals, "ood" for the OOD-Difficulty eval (held-out, larger operands).
# "train" was calibrated on pretrained Qwen3-1.7B (thinking off) on Nov 30 2026 with math_calibrate.sh: forced-branch path completion
# add 0.80 (easy target 70-90%), mul 0.43 (medium 30-60%), mod 0.28 (hard 10-30%). See results/graph_marl/calib_B/.
MATH_PARAMS = {
    "train": {"add": {"lo": 10000, "hi": 99999}, "mul": {"lo": 21, "hi": 149}, "mod": {"lo": 11, "hi": 99, "mlo": 7, "mhi": 13}},
    "ood": {"add": {"lo": 100000, "hi": 999999}, "mul": {"lo": 150, "hi": 399}, "mod": {"lo": 100, "hi": 299, "mlo": 14, "mhi": 23}},
}
DEFAULTS = dict(
    seed=0, B=3, H=2, L=3,
    root_B=None,        # branching of the root only (forced-branch evals use root_B=1)
    irregular=None,     # list of branching factors; each junction samples its own (OOD-Topology)
    exits="all",        # number of exit terminals, sampled uniformly without replacement, or "all"
    block_families=(),  # math env: terminals under these families are never exits (OOD-Easy-Blocked)
    extra_moves=2,      # move budget = (L + 1) * H + extra_moves: one terminal, not a second one
    extra_turns=4,      # turn budget = 2 x move budget + doors on a path + extra_turns (tool calls of any kind: a look before every move still fits)
    tokens=1024,        # generation budget per agent for the whole episode
    turn_tokens=96,     # max generated tokens per turn
    math=None,          # None, or dict(families=[...], level="train"|"ood", gates=1, compositional=False, params={...}, wrong_cost=1)
)


def make_problem(fam, rng, p):
    """(question text, integer answer) for one challenge of family `fam` with operand ranges p."""
    if fam == "add":
        a, b = rng.randint(p["lo"], p["hi"]), rng.randint(p["lo"], p["hi"])
        if rng.random() < 0.5:
            return f"{a} + {b}", a + b
        a, b = max(a, b), min(a, b)
        return f"{a} - {b}", a - b
    if fam == "mul":
        a, b = rng.randint(p["lo"], p["hi"]), rng.randint(p["lo"], p["hi"])
        return f"{a} * {b}", a * b
    if fam == "mod":
        a, m = rng.randint(p["lo"], p["hi"]), rng.randint(p["mlo"], p["mhi"])
        return f"{a}^2 mod {m}", (a * a) % m
    raise ValueError(fam)


def parse_int(s):
    """Integer value of a submitted answer ("1,234", " 42 ", "= 42", "42.0"), or None."""
    m = re.search(r"-?\d[\d,_ ]*(?:\.0+)?", str(s))
    if not m:
        return None
    t = re.sub(r"[,_ ]", "", m.group(0)).split(".")[0]
    try:
        return int(t)
    except ValueError:
        return None


class Maze:
    def __init__(self, spec):
        self.spec = s = {**DEFAULTS, **spec}
        seed = s["seed"]
        r_struct, r_ids, r_exit, r_math = (random.Random(f"{seed}-{k}") for k in ("struct", "ids", "exits", "math"))
        self.H, self.L = int(s["H"]), int(s["L"])
        self.nodes = []

        def add(kind, parent, branch, depth, pos=None):
            n = dict(i=len(self.nodes), kind=kind, parent=parent, kids=[], branch=branch, depth=depth, pos=pos, term=None, gate=None, fam=None)
            self.nodes.append(n)
            if parent is not None:
                self.nodes[parent]["kids"].append(n["i"])
            return n["i"]

        def grow(j, depth, branch):
            if depth == 0 and s["root_B"]:
                b = int(s["root_B"])
            else:
                b = r_struct.choice(list(s["irregular"])) if s["irregular"] else int(s["B"])
            for c in range(b):
                br = c if depth == 0 else branch
                prev = j
                for p in range(self.L):
                    prev = add("corridor", prev, br, depth, p)     # depth of a corridor = depth of the junction it leaves
                child = add("terminal" if depth + 1 == self.H else "junction", prev, br, depth + 1)
                if depth + 1 < self.H:
                    grow(child, depth + 1, br)

        self.root = add("start", None, None, 0)
        grow(self.root, 0, None)
        self.terminals = [n["i"] for n in self.nodes if n["kind"] == "terminal"]
        for t, i in enumerate(self.terminals):
            self.nodes[i]["term"] = t
        self.n_branches = len(self.nodes[self.root]["kids"])
        # random room ids, fresh every episode
        pool = range(100, 1000) if len(self.nodes) <= 700 else range(1000, 10000)
        for n, rid in zip(self.nodes, r_ids.sample(pool, len(self.nodes))):
            n["id"] = str(rid)
        self.by_id = {n["id"]: n["i"] for n in self.nodes}
        # math gates: one family per root branch, mapping reshuffled every episode
        self.math = m = ({"families": list(FAMILIES), "level": "train", "gates": 1, "compositional": False, "params": None, "wrong_cost": 1, **s["math"]} if s["math"] is not None else None)
        self.branch_family = None
        self.gates_per_path = 0
        if m:
            fams = list(m["families"])
            order = fams[:]
            r_math.shuffle(order)
            self.branch_family = [order[b % len(order)] for b in range(self.n_branches)]
            params = {**MATH_PARAMS[m["level"]], **(m["params"] or {})}
            g = max(1, min(int(m["gates"]), self.L))
            gate_pos = {self.L // 2} if g == 1 else {round(k * (self.L - 1) / (g - 1)) for k in range(g)}     # evenly spaced along each corridor
            self.gates_per_path = len(gate_pos) * self.H
            for n in self.nodes:
                if n["branch"] is not None:
                    n["fam"] = self.branch_family[n["branch"]]
                if n["kind"] == "corridor" and n["pos"] in gate_pos:
                    fam = self.branch_family[n["branch"]]
                    if m["compositional"] and n["depth"] > 0:      # deeper segments use a different family than the branch's own
                        fam = fams[(fams.index(fam) + n["depth"]) % len(fams)]
                    q, a = make_problem(fam, r_math, params[fam])
                    n["gate"] = dict(fam=fam, q=q, ans=a)
        # exits
        blocked = set(s["block_families"] or ())
        cand = [t for t in self.terminals if not (self.branch_family and self.branch_family[self.nodes[t]["branch"]] in blocked)]
        E = len(cand) if s["exits"] == "all" else min(int(s["exits"]), len(cand))
        self.exits = set(r_exit.sample(cand, E))
        self.budget_moves = (self.L + 1) * self.H + int(s["extra_moves"])
        self.budget_turns = 2 * self.budget_moves + self.gates_per_path + int(s["extra_turns"])

    # ---- observations ----
    def _adj(self, n):
        ids = ([n["parent"]] if n["parent"] is not None else []) + n["kids"]
        return sorted(ids, key=lambda i: int(self.nodes[i]["id"]))     # same order for every agent; carries no information about exits

    def describe(self, w, detail=False):
        n = self.nodes[w.pos]
        label = {"start": "start room", "junction": "junction", "corridor": "corridor", "terminal": "dead end"}[n["kind"]]
        out = f"Room {n['id']} ({label})."
        if n["kind"] == "terminal":
            if w.pos in self.exits:
                return out + " This room is an EXIT. You escaped the maze."
            out += " There is no exit here."
        if n["gate"]:
            if w.pos in w.unlocked:
                out += " The door here is unlocked."
            else:
                out += f" A locked door blocks the way deeper. Challenge ({FAMILY_NAME[n['gate']['fam']]}): compute {n['gate']['q']}. Answer with submit_answer."
        parts = []
        for i in self._adj(n):
            a, tag = self.nodes[i], []
            if detail:
                tag.append({"start": "start room", "junction": "junction", "corridor": "corridor", "terminal": "dead end"}[a["kind"]])
            if self.math and n["kind"] == "start":
                tag.append(f"path with {FAMILY_NAME[self.branch_family[a['branch']]]} challenges")
            if i == w.prev:
                tag.append("you came from there")
            parts.append(a["id"] + (f" ({', '.join(tag)})" if tag else ""))
        return out + f" Adjacent rooms: {', '.join(parts)}. Moves left: {w.moves}."

    # ---- actions ----
    def act(self, w, name, args):
        """Apply one tool call for walker w; returns the observation text. Sets w.done / w.success / w.end."""
        n = self.nodes[w.pos]
        if name == "look":
            return self.describe(w, detail=True)
        if name == "move":
            rid = str(args.get("room_id", "")).strip().lstrip("#")
            rid = re.sub(r"^(room|Room)\s*", "", rid)
            tgt = self.by_id.get(rid)
            if tgt is None or tgt not in self._adj(n):
                w.invalid += 1
                return f"Room {rid or '?'} is not adjacent to room {n['id']}. " + self.describe(w)
            if n["gate"] and w.pos not in w.unlocked and tgt in n["kids"]:
                w.invalid += 1
                return f"The door to room {rid} is locked. Answer the challenge first with submit_answer: compute {n['gate']['q']}."
            w.prev, w.pos = w.pos, tgt
            w.moves -= 1
            w.path.append(tgt)
            t = self.nodes[tgt]
            if t["branch"] is not None and (not w.branches or w.branches[-1] != t["branch"]):
                w.branches.append(t["branch"])
            if t["kind"] == "terminal":
                w.terms.append(t["term"])
                if tgt in self.exits:
                    w.done, w.success, w.end = True, True, "exit"
                    return self.describe(w)
            out = self.describe(w)
            if w.moves <= 0:
                w.done, w.end = True, "moves"
                out += " You are out of moves."
            return out
        if name == "submit_answer":
            if not n["gate"] or w.pos in w.unlocked:
                w.invalid += 1
                return "There is no locked door in this room. " + self.describe(w)
            got = parse_int(args.get("answer", ""))
            if got is not None and got == n["gate"]["ans"]:
                w.unlocked.add(w.pos)
                w.solved.append(n["gate"]["fam"])
                return "Correct. " + self.describe(w)
            w.wrong.append(n["gate"]["fam"])
            w.moves -= int(self.math["wrong_cost"])
            if w.moves <= 0:
                w.done, w.end = True, "moves"
                return "Incorrect. You are out of moves."
            return f"Incorrect. That cost {self.math['wrong_cost']} move. Moves left: {w.moves}. Try again: compute {n['gate']['q']}."
        w.invalid += 1
        return f"Unknown tool {name!r}. " + self.describe(w)


class Walker:
    """One agent's state in a Maze."""

    def __init__(self, maze):
        self.pos, self.prev = maze.root, None
        self.moves, self.turns = maze.budget_moves, maze.budget_turns
        self.done, self.success, self.end = False, False, None
        self.path, self.branches, self.terms = [maze.root], [], []
        self.unlocked, self.solved, self.wrong, self.invalid = set(), [], [], 0

    def summary(self, maze):
        n = maze.nodes[self.pos]
        br = self.branches[-1] if self.branches else None
        return dict(success=int(self.success), end=self.end, branch=br, first_branch=self.branches[0] if self.branches else None,
                    terminal=self.terms[-1] if self.terms else None, n_terms=len(set(self.terms)), depth_reached=max(maze.nodes[i]["depth"] for i in self.path),
                    moves_used=maze.budget_moves - self.moves, invalid=self.invalid, path=self.path, solved=self.solved, wrong=self.wrong,
                    family=(maze.branch_family[br] if maze.branch_family and br is not None else None), reached_terminal=int(bool(self.terms)), last_kind=n["kind"])


def strategy_of(a, kind):
    """Strategy label of one agent summary: 'terminal' | 'branch' | 'family'."""
    return {"terminal": a["terminal"], "branch": a["branch"], "family": a["family"]}[kind]


def n_strategies(maze, kind):
    return {"terminal": len(maze.terminals), "branch": maze.n_branches, "family": len(set(maze.branch_family or [None]))}[kind]


def team_metrics(maze, agents, strategy="terminal"):
    """Team-level outcome and diversity numbers from the agents' summaries (see EXPERIMENT_SPEC.md sections 5 and 7)."""
    N = len(agents)
    R = [a["success"] for a in agents]
    S = n_strategies(maze, strategy)
    succ = {strategy_of(a, strategy) for a in agents if a["success"] and strategy_of(a, strategy) is not None}
    terms = {a["terminal"] for a in agents if a["terminal"] is not None}
    brs = {a["branch"] for a in agents if a["branch"] is not None}
    sets = [set(a["path"]) - {maze.root} for a in agents]
    pairs = [(x, y) for i, x in enumerate(sets) for y in sets[i + 1:]]
    overlap = sum(len(x & y) / len(x | y) for x, y in pairs if x | y) / max(1, sum(1 for x, y in pairs if x | y))
    return dict(team_success=float(max(R)), mean_success=sum(R) / N, coverage=len(succ) / min(N, S), n_success_strategies=len(succ),
                uniq_terminals=len(terms), uniq_branches=len(brs), term_cov=len(terms) / min(N, len(maze.terminals)), branch_cov=len(brs) / min(N, maze.n_branches),
                overlap=overlap, reached_terminal=sum(a["reached_terminal"] for a in agents) / N, invalid=sum(a["invalid"] for a in agents) / N,
                moves_used=sum(a["moves_used"] for a in agents) / N, n_exits=len(maze.exits), n_terminals=len(maze.terminals))
