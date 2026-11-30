"""Curves and convention analysis for maze runs, from the per-team logs (local synced copy or on the pod).

For every eval step and split: team success, agent success, successful-strategy coverage, unique dead ends / root branches, and
two numbers that separate learned stochasticity from learned coordination (EXPERIMENT_SPEC.md section 6 controls):
  choice entropy  entropy (bits) of which LISTED root branch the agents commit to (their last departure from the start room), pooled
                  over agents (0 = always the same one, log2(3) = 1.58 = uniform over 3 branches)
  agent MI        mutual information (bits) between the agent's index and the listed root branch it commits to
                  (0 = the choice ignores who you are; log2(3) = 1.58 would be a perfect agent-indexed assignment over 3 branches)
Room numbers are random per episode, so "listed position" (rank in ascending number order) is the only stable handle on a choice;
it is recomputed here from the logged path and the maze spec.
Usage: python analyze.py RUN_DIR [RUN_DIR ...] [--splits d1,d9] [--json OUT.json] [--last]"""
import collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_env import Maze
from specs import val_specs, train_spec

_MAZE = {}


def maze_for(spec):
    k = json.dumps(spec, sort_keys=True)
    if k not in _MAZE:
        _MAZE[k] = Maze(spec)
    return _MAZE[k]


def ranks(maze, path):
    """[(junction node, listed position)] for each choice the agent made at a junction: listed position = 0-based rank of the room it
    took among the junction's forward rooms in ascending room number (the order they are shown in)."""
    out = []
    for a, b in zip(path, path[1:]):
        kids = sorted(maze.nodes[a]["kids"], key=lambda i: int(maze.nodes[i]["id"]))
        if len(kids) > 1 and b in kids:
            out.append((a, kids.index(b)))
    return out


def root_choice(maze, path):
    """Listed position of the root branch the agent finally committed to (its last departure from the start room), or None."""
    rk = [r for a, r in ranks(maze, path) if a == maze.root]
    return rk[-1] if rk else None


def H(c):
    n = sum(c.values())
    return -sum(v / n * math.log2(v / n) for v in c.values() if v) if n else 0.0


def convention(recs, spec_of):
    """(choice entropy, agent MI) at the start room over the given team records."""
    pooled, per = collections.Counter(), collections.defaultdict(collections.Counter)
    for r in recs:
        m = maze_for(spec_of(r))
        for a in r["agents"]:
            rk = root_choice(m, a["path"])
            if rk is not None:
                pooled[rk] += 1; per[a["k"]][rk] += 1
    n = sum(pooled.values())
    mi = H(pooled) - sum(sum(c.values()) / n * H(c) for c in per.values()) if n else 0.0
    return H(pooled), max(0.0, mi), {k: [round(per[k][j] / max(1, sum(per[k].values())), 2) for j in range(max(pooled) + 1 if pooled else 0)] for k in sorted(per)}


def analyze(run):
    meta = json.load(open(f"{run}/data/meta.json")) if os.path.exists(f"{run}/data/meta.json") else {"exp": "A", "setting": "full", "n_val": 512, "think": False, "math_params": None}
    kw = dict(think=meta.get("think", False), math_params=meta.get("math_params"))
    n_split = len(val_specs(meta["exp"], 1))
    vs = {sp["seed"]: sp for _, sp in val_specs(meta["exp"], meta["n_val"] // n_split, **kw)}
    by = collections.defaultdict(list)
    for kind in ("val", "train"):
        p = f"{run}/teams/{kind}_teams.jsonl"
        if os.path.exists(p):
            for l in open(p):
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                by[(kind, r["step"], r["split"])].append(r)
    for key, rs in by.items():          # a run resumed from a checkpoint redoes some steps: keep only the latest attempt of each step
        if all("t_done" in r for r in rs):
            last = max(r["t_done"] for r in rs)
            by[key] = [r for r in rs if r["t_done"] > last - 300]
    m = lambda rs, k: sum(float(r.get(k) or 0) for r in rs) / max(1, len(rs))
    rows = []
    for (kind, step, split), rs in sorted(by.items()):
        spec_of = (lambda r: vs[r["seed"]]) if kind == "val" else (lambda r: train_spec(meta["exp"], meta["setting"], r["seed"], **kw))
        ent, mi, per = convention(rs, spec_of)
        fam = collections.Counter(a["family"] for r in rs for a in r["agents"] if a.get("family"))
        solved = collections.Counter(f for r in rs for a in r["agents"] for f in a["solved"]); wrong = collections.Counter(f for r in rs for a in r["agents"] for f in a["wrong"])
        rows.append(dict(kind=kind, step=step, split=split, n=len(rs), choice_entropy=ent, agent_mi=mi, per_agent=per,
                         family_share={f: fam[f] / max(1, sum(fam.values())) for f in fam}, door_acc={f: solved[f] / max(1, solved[f] + wrong[f]) for f in set(solved) | set(wrong)},
                         **{k: m(rs, k) for k in ("team_success", "mean_success", "coverage", "uniq_terminals", "uniq_branches", "reached_terminal", "overlap", "turns", "gen_tokens", "invalid", "gates_solved", "gates_wrong", "score")}))
    return dict(run=os.path.basename(run.rstrip("/")), meta=meta, rows=rows)


def analyze_final(dirpath, exp, n_per_split, **kw):
    """Rows (kind='final') for a standalone eval directory written by eval_standalone.py / ops/final_eval.sh."""
    vs = {sp["seed"]: sp for _, sp in val_specs(exp, n_per_split, **kw)}
    by = collections.defaultdict(list)
    for l in open(f"{dirpath}/teams.jsonl"):
        r = json.loads(l); by[r["split"]].append(r)
    m = lambda rs, k: sum(float(r.get(k) or 0) for r in rs) / max(1, len(rs))
    se = lambda rs, k: (lambda x: (x * (1 - x) / max(1, len(rs))) ** 0.5)(m(rs, k))          # binomial standard error (for 0/1 team success)
    rows = []
    for split, rs in by.items():
        ent, mi, per = convention(rs, lambda r: vs[r["seed"]])
        fam = collections.Counter(a["family"] for r in rs for a in r["agents"] if a.get("family"))
        solved = collections.Counter(f for r in rs for a in r["agents"] for f in a["solved"]); wrong = collections.Counter(f for r in rs for a in r["agents"] for f in a["wrong"])
        rows.append(dict(kind="final", split=split, n=len(rs), choice_entropy=ent, agent_mi=mi, per_agent=per, team_success_se=se(rs, "team_success"),
                         family_share={f: fam[f] / max(1, sum(fam.values())) for f in fam}, door_acc={f: solved[f] / max(1, solved[f] + wrong[f]) for f in set(solved) | set(wrong)},
                         **{k: m(rs, k) for k in ("team_success", "mean_success", "coverage", "uniq_terminals", "uniq_branches", "reached_terminal", "overlap", "turns", "gen_tokens", "invalid", "gates_solved", "gates_wrong")}))
    return rows


if __name__ == "__main__":
    runs = [a for a in sys.argv[1:] if not a.startswith("--") and os.path.isdir(a)]
    want = sys.argv[sys.argv.index("--splits") + 1].split(",") if "--splits" in sys.argv else None
    out = [analyze(r) for r in runs]
    for o in out:
        print(f"\n## {o['run']}  ({o['meta']['exp']}, trained at {o['meta']['setting']})")
        print("| eval step | split | teams | team success | agent success | successful coverage | unique dead ends | unique branches | choice entropy (bits) | agent MI (bits) | P(listed room) per agent |\n|" + "---|" * 11)
        ev = [r for r in o["rows"] if r["kind"] == "val" and (want is None or r["split"] in want)]
        if "--last" in sys.argv and ev:
            ev = [r for r in ev if r["step"] in (0, max(x["step"] for x in ev))]
        for r in ev:
            print(f"| {r['step']} | {r['split']} | {r['n']} | {r['team_success']:.3f} | {r['mean_success']:.3f} | {r['coverage']:.3f} | {r['uniq_terminals']:.2f} | {r['uniq_branches']:.2f} | {r['choice_entropy']:.2f} | {r['agent_mi']:.2f} | {' '.join(str(v) for v in r['per_agent'].values())} |")
    if "--json" in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"))
