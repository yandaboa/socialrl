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

ENV_VERSION = "s3x-env-1"       # bump when observation text, error behaviour or generation changes
DEAD_END_NOTICE = "Dead end: the only door of this room leads back."


class Tree:
    def __init__(self, seed, b=3, c=10, d=2, digits=4):
        self.seed, self.b, self.c, self.d = str(seed), b, c, d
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
        self.exit = self.label[r_exit.choice(leaves)]
        self.shortest = c * d
        self.map_hash = hashlib.sha256(json.dumps([self.start, self.exit, sorted(self.doors.items())]).encode()).hexdigest()[:16]

    # ---- evaluator-only helpers (never given to explorers) ----
    def path_to(self, room):
        p = []
        while room is not None:
            p.append(room); room = self.parent[room]
        return p[::-1]

    def subtree_has_exit(self, fork, door):
        """Is the exit behind `door` as seen from `fork` (door must be adjacent to fork)?"""
        p = self.path_to(self.exit)
        if door == self.parent[fork]:          # going back up: exit is anywhere not below fork
            return fork not in p
        return door in p

    def exit_door_index(self):
        """Position (0-based, among the forward doors in listed order) of the exit's door at each fork on the exit path."""
        p, out = self.path_to(self.exit), []
        for i, r in enumerate(p[:-1]):
            fwd = [x for x in self.doors[r] if x != self.parent[r]]
            if len(fwd) > 1:
                out.append(fwd.index(p[i + 1]))
        return out

    def manifest(self, split):
        return {"env": ENV_VERSION, "split": split, "seed": self.seed, "b": self.b, "c": self.c, "d": self.d, "map_hash": self.map_hash, "start": self.start,
                "exit": self.exit, "exit_door_index": self.exit_door_index(), "adjacency": {k: list(v) for k, v in self.doors.items()}}


class Position:
    """One explorer's private, mutable position."""

    def __init__(self, tree):
        self.room, self.arrived_from, self.moves, self.visited, self.at_exit = tree.start, None, 0, [tree.start], False


def observe(tree, pos):
    o = {"room": pos.room, "doors": list(tree.doors[pos.room]), "exit": pos.room == tree.exit, "arrived_from": pos.arrived_from}
    if len(o["doors"]) == 1 and pos.room != tree.start and not o["exit"]:
        o["notice"] = DEAD_END_NOTICE
    return o


def move(tree, pos, target):
    """Apply move(target). A target that is not a door of the current room changes nothing and returns an error observation."""
    target = str(target).strip()
    if target not in tree.doors[pos.room]:
        return {"error": f"{target or 'That'} is not a door of your current room. You did not move.", **observe(tree, pos)}, False
    pos.arrived_from, pos.room = pos.room, target
    pos.moves += 1; pos.visited.append(target)
    pos.at_exit = target == tree.exit
    return observe(tree, pos), True


def render(obj):
    return json.dumps(obj)       # '{"room": "R4821", "doors": ["R1937", "R7550"], "exit": false, "arrived_from": "R1937"}'


# ---- frozen split pools (Table 3: 1,024 / 32 / 32 training / development / evaluation trees at each depth) ----
POOLS = {"train": 1024, "dev": 32, "eval": 32}


def tree_seed(depth, split, i):
    return f"s3x/d{depth}/{split}/{i:04d}"


def pool(depth, split, n=None, **kw):
    return [Tree(tree_seed(depth, split, i), d=depth, **kw) for i in range(POOLS[split] if n is None else n)]
