"""Search trees for the s³ decentralized-exploration task (arXiv 2611.08615, Appendix H, Table 3).

A tree has branching b, corridor length c and depth d. From every junction b doors lead into corridors of c rooms; the last room
of a corridor is the next junction, and after d levels the corridor ends are dead ends, one of which is the exit.
b=3, c=10: d=2 -> 121 rooms, 9 dead ends, 20 moves to a dead end; d=3 -> 391 rooms, 27 dead ends, 30 moves.

`Tree` is immutable and is only ever held by the environment side (`World` in episode.py). Explorers get observations:
    {"room": "R4821", "doors": ["R1937", "R7550"], "exit": false, "arrived_from": "R1937"}
Door order is shuffled once per room when the tree is built and is then the same for every agent and every visit (the list
includes the door the agent came through). Room labels, door order and the exit come from three independent random streams,
so labels carry no information about the exit."""
import hashlib
import json
import random

ENV_VERSION = "s3x-env-1"       # bump when observation text, error behaviour or generation changes (setting A; unchanged by the additions below)

# ---- setting B: arithmetic families guarding the first-level branches ----
FAMILIES = ("add", "mul", "mod")
FAMILY_NAME = {"add": "addition/subtraction", "mul": "multiplication", "mod": "modular arithmetic"}
# Difficulty levels per family, easiest first: operand ranges (mod: base range and modulus range). Which level each family uses in RL
# and in the evaluations is set after calibrating on the post-SFT policy (README, setting B).
LEVELS = {"add": [{"lo": 100, "hi": 999}, {"lo": 1000, "hi": 9999}, {"lo": 10000, "hi": 99999}, {"lo": 100000, "hi": 999999}, {"lo": 10 ** 7, "hi": 10 ** 8 - 1}],
          "mul": [{"lo": 3, "hi": 12}, {"lo": 11, "hi": 30}, {"lo": 21, "hi": 60}, {"lo": 41, "hi": 149}, {"lo": 150, "hi": 399}],
          "mod": [{"lo": 5, "hi": 20, "mlo": 3, "mhi": 7}, {"lo": 11, "hi": 50, "mlo": 5, "mhi": 11}, {"lo": 11, "hi": 99, "mlo": 7, "mhi": 13}, {"lo": 50, "hi": 199, "mlo": 11, "mhi": 19}, {"lo": 100, "hi": 299, "mlo": 14, "mhi": 23}]}
MAX_ATTEMPTS = 2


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
    a, m = rng.randint(p["lo"], p["hi"]), rng.randint(p["mlo"], p["mhi"])
    return f"{a}^2 mod {m}", (a * a) % m


def parse_int(s):
    """Integer value of a submitted answer ("1,234", " 42 ", "= 42", "42.0"), or None."""
    import re
    m = re.search(r"-?\d[\d,_ ]*(?:\.0+)?", str(s))
    if not m:
        return None
    try:
        return int(re.sub(r"[,_ ]", "", m.group(0)).split(".")[0])
    except ValueError:
        return None
DEAD_END_NOTICE = "Dead end: the only door of this room leads back."
SEALED_NOTICE = "Two wrong answers: this door is sealed for you. The only way on is back."


class Tree:
    def __init__(self, seed, b=3, c=10, d=2, digits=4, exits=1, math=None):
        """exits: how many dead ends are exits: 1 (the paper's task), an integer, or "all".
        math (setting B): None, or a dict: levels {"add": i, "mul": j, "mod": k} or "mix" (a random level per door; demonstrations);
        families: list of b families for the start room's doors in listed order (default: a random assignment of add / mul / mod);
        block: families under which no dead end is an exit; compositional: second-level doors use a different family."""
        self.seed, self.b, self.c, self.d, self.n_exits = str(seed), b, c, d, exits
        r_lab, r_door, r_exit = (random.Random(f"{seed}|{s}") for s in ("labels", "doors", "exit"))
        parent, depth, level, leaves, forks = [None], [0], [0], [], [0]     # room 0 is the start; level = junction level
        frontier = [0]
        for lvl in range(1, d + 1):
            nxt = []
            for j in frontier:
                for _ in range(b):
                    prev = j
                    for _ in range(c):          # a corridor is c newly allocated rooms; its last room is the junction / dead end
                        parent.append(prev); depth.append(depth[prev] + 1); level.append(lvl)
                        prev = len(parent) - 1
                    nxt.append(prev)
            frontier = nxt
            (forks if lvl < d else leaves).extend(nxt)
        n = len(parent)
        nums = r_lab.sample(range(10 ** (digits - 1), 10 ** digits), n)     # unique, fixed width; raises if the range is too small
        self.label = [f"R{x}" for x in nums]
        nb = [[] for _ in range(n)]
        for i in range(1, n):
            nb[i].append(parent[i]); nb[parent[i]].append(i)
        for lst in nb:
            r_door.shuffle(lst)
        self.n, self.start = n, self.label[0]
        self.doors = {self.label[i]: tuple(self.label[j] for j in nb[i]) for i in range(n)}      # ordered, persisted
        self.parent = {self.label[i]: (self.label[parent[i]] if parent[i] is not None else None) for i in range(n)}
        self.depth = {self.label[i]: depth[i] for i in range(n)}
        self.leaves = tuple(self.label[i] for i in leaves)
        self.forks = tuple(self.label[i] for i in forks)
        ex = [r_exit.choice(leaves)] if exits == 1 else (list(leaves) if exits == "all" else r_exit.sample(leaves, int(exits)))
        self.exits = frozenset(self.label[i] for i in ex)
        self.exit = self.label[ex[0]]               # the exit of a one-exit tree (first of several otherwise)
        self.shortest = c * d
        self.map_hash = hashlib.sha256(json.dumps([self.start, self.exit if exits == 1 else sorted(self.exits), sorted(self.doors.items())]).encode()).hexdigest()[:16]
        self.family, self.gates, self.math = {}, {}, math      # setting B: start-room door -> family; gate room -> locked door and challenge
        if math is not None:
            r_fam, r_math = random.Random(f"{seed}|families"), random.Random(f"{seed}|math")
            fams = list(math.get("families") or r_fam.sample(FAMILIES, len(FAMILIES)))
            self.family = {door: fams[i % len(fams)] for i, door in enumerate(self.doors[self.start])}
            lv = math.get("levels", "mix")
            for i in range(1, n):                      # one locked door per corridor, half-way along it
                top = parent[i]
                while depth[top] % c:
                    top = parent[top]
                if depth[i] - depth[top] == c // 2:
                    room = self.label[i]
                    fam = self.family_of(room)
                    if math.get("compositional") and depth[top] > 0:
                        fam = FAMILIES[(FAMILIES.index(fam) + 1 + r_math.randrange(2)) % 3]
                    p = LEVELS[fam][r_math.randrange(4) if lv == "mix" else lv[fam]]
                    q, ans = make_problem(fam, r_math, p)
                    onward = next(self.label[j] for j in range(n) if parent[j] == i)
                    self.gates[room] = {"door": onward, "challenge": q, "answer": ans, "family": fam}
            blocked = set(math.get("block") or ())
            if blocked:
                ok = [i for i in leaves if self.family_of(self.label[i]) not in blocked]
                ex = ok if exits == "all" else r_exit.sample(ok, min(len(ok), 1 if exits == 1 else int(exits)))
                self.exits = frozenset(self.label[i] for i in ex); self.exit = self.label[ex[0]]
            self.map_hash = hashlib.sha256(json.dumps([self.map_hash, sorted(self.family.items()), sorted((k, v["challenge"]) for k, v in self.gates.items()), sorted(self.exits)]).encode()).hexdigest()[:16]

    # ---- evaluator-only helpers (never given to explorers) ----
    def path_to(self, room):
        p = []
        while room is not None:
            p.append(room); room = self.parent[room]
        return p[::-1]

    def subtree_has_exit(self, fork, door):
        """Is the exit behind `door` as seen from `fork` (door must be adjacent to fork)?"""
        for e in self.exits:
            p = self.path_to(e)
            if (fork not in p) if door == self.parent[fork] else (door in p):      # door back up: an exit anywhere not below fork
                return True
        return False

    def exit_door_index(self):
        """Position (0-based, among the forward doors in listed order) of the exit's door at each fork on the exit path."""
        p, out = self.path_to(self.exit), []
        for i, r in enumerate(p[:-1]):
            fwd = [x for x in self.doors[r] if x != self.parent[r]]
            if len(fwd) > 1:
                out.append(fwd.index(p[i + 1]))
        return out

    def family_of(self, room):
        """Arithmetic family of the first-level branch `room` lies in (setting B)."""
        p = self.path_to(room)
        return self.family.get(p[1]) if len(p) > 1 else None

    def manifest(self, split):
        return {"env": ENV_VERSION, "split": split, "seed": self.seed, "b": self.b, "c": self.c, "d": self.d, "map_hash": self.map_hash, "start": self.start,
                "exit": self.exit, "exit_door_index": self.exit_door_index(), "adjacency": {k: list(v) for k, v in self.doors.items()}}


class Position:
    """One explorer's private, mutable position."""

    def __init__(self, tree):
        self.room, self.arrived_from, self.moves, self.visited, self.at_exit = tree.start, None, 0, [tree.start], False
        self.unlocked, self.sealed, self.attempts, self.solved, self.wrong = set(), set(), {}, [], []      # setting B: this explorer's own doors


def observe(tree, pos):
    o = {"room": pos.room, "doors": list(tree.doors[pos.room]), "exit": pos.room in tree.exits, "arrived_from": pos.arrived_from}
    if len(o["doors"]) == 1 and pos.room != tree.start and not o["exit"]:
        o["notice"] = DEAD_END_NOTICE
    if tree.family and pos.room == tree.start:
        o["signs"] = {d: FAMILY_NAME[f] for d, f in tree.family.items()}
    g = tree.gates.get(pos.room)
    if g and pos.room in pos.sealed:
        o["sealed"] = {"door": g["door"]}; o["notice"] = SEALED_NOTICE
    elif g and pos.room not in pos.unlocked:
        o["locked"] = {"door": g["door"], "challenge": g["challenge"], "attempts_left": MAX_ATTEMPTS - pos.attempts.get(pos.room, 0)}
    return o


def submit(tree, pos, answer):
    """Answer the challenge on the locked door of the current room. Two attempts per door, then it is sealed for this explorer."""
    g = tree.gates.get(pos.room)
    if not g or pos.room in pos.unlocked or pos.room in pos.sealed:
        return {"error": "There is no locked door to answer in this room.", **observe(tree, pos)}, False
    if parse_int(answer) == g["answer"]:
        pos.unlocked.add(pos.room); pos.solved.append(g["family"])
        return {"result": "correct", **observe(tree, pos)}, True
    pos.attempts[pos.room] = pos.attempts.get(pos.room, 0) + 1; pos.wrong.append(g["family"])
    if pos.attempts[pos.room] >= MAX_ATTEMPTS:
        pos.sealed.add(pos.room)
    return {"result": "wrong", **observe(tree, pos)}, True


def move(tree, pos, target):
    """Apply move(target). A target that is not a door of the current room changes nothing and returns an error observation."""
    target = str(target).strip()
    g = tree.gates.get(pos.room)
    if g and target == g["door"] and pos.room not in pos.unlocked:
        why = "is sealed for you" if pos.room in pos.sealed else "is locked; answer its challenge with submit_answer first"
        return {"error": f"The door to {target} {why}. You did not move.", **observe(tree, pos)}, False
    if target not in tree.doors[pos.room]:
        return {"error": f"{target or 'That'} is not a door of your current room. You did not move.", **observe(tree, pos)}, False
    pos.arrived_from, pos.room = pos.room, target
    pos.moves += 1; pos.visited.append(target)
    pos.at_exit = target in tree.exits
    return observe(tree, pos), True


def render(obj):
    return json.dumps(obj)       # '{"room": "R4821", "doors": ["R1937", "R7550"], "exit": false, "arrived_from": "R1937"}'


# ---- frozen split pools (Table 3: 1,024 / 32 / 32 training / development / evaluation trees at each depth) ----
POOLS = {"train": 1024, "dev": 32, "eval": 32}


def tree_seed(depth, split, i):
    return f"s3x/d{depth}/{split}/{i:04d}"


def pool(depth, split, n=None, **kw):
    return [Tree(tree_seed(depth, split, i), d=depth, **kw) for i in range(POOLS[split] if n is None else n)]


def tree_from_spec(spec):
    """Tree described by a dataset row: {"seed", "d", "exits", ...}."""
    return Tree(spec["seed"], d=spec.get("d", 2), exits=spec.get("exits", 1), **{k: spec[k] for k in ("b", "c", "math") if k in spec})


def first_door_of(tree, room):
    """The door of the start room that leads toward `room` (None for the start room itself)."""
    p = tree.path_to(room)
    return p[1] if len(p) > 1 else None
