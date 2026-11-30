"""Scripted reference policies on the eval mazes (no model): the controls of EXPERIMENT_SPEC.md section 6.
  random  every agent picks a uniformly random forward room at each junction (independent stochastic agents)
  assign  explicit non-redundant assignment: agent k takes the (k mod b)-th listed branch at the root, the next digit of k at the next junction, ...
  same    every agent takes the first listed forward room (zero diversity)
Math doors are answered correctly with probability --solve FAM=p (default 1.0); a scripted agent retries until it is out of moves.
Usage: python scripted.py A|B [--n 2000] [--agents 4] [--solve add=0.9,mul=0.5,mod=0.2]"""
import argparse, collections, random
from graph_env import Maze, Walker, team_metrics
from specs import val_specs


def run_agent(maze, k, policy, rng, solve):
    w, depth_choice = Walker(maze), k
    while not w.done:
        n = maze.nodes[w.pos]
        if n["gate"] and w.pos not in w.unlocked:
            ok = rng.random() < solve.get(n["gate"]["fam"], 1.0)
            maze.act(w, "submit_answer", {"answer": str(n["gate"]["ans"] if ok else n["gate"]["ans"] + 1)})
            continue
        kids = [i for i in maze._adj(n) if i in n["kids"]]
        if not kids:
            break
        if len(kids) == 1:
            c = kids[0]
        elif policy == "random":
            c = rng.choice(kids)
        elif policy == "assign":
            c, depth_choice = kids[depth_choice % len(kids)], depth_choice // len(kids)
        else:
            c = kids[0]
        maze.act(w, "move", {"room_id": maze.nodes[c]["id"]})
    return w.summary(maze)


def evaluate(exp, n, N, solve, strategy):
    rng, out = random.Random(0), collections.defaultdict(lambda: collections.defaultdict(list))
    for split, spec in val_specs(exp, n):
        maze = Maze(spec)
        for pol in ("random", "assign", "same"):
            tm = team_metrics(maze, [run_agent(maze, k, pol, rng, solve) for k in range(N)], strategy)
            for key in ("team_success", "mean_success", "coverage", "uniq_terminals", "uniq_branches"):
                out[split][f"{pol}/{key}"].append(tm[key])
    return {s: {k: sum(v) / len(v) for k, v in d.items()} for s, d in out.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("exp"); ap.add_argument("--n", type=int, default=2000); ap.add_argument("--agents", type=int, default=4); ap.add_argument("--solve", default="")
    a = ap.parse_args()
    solve = {k: float(v) for k, v in (kv.split("=") for kv in a.solve.split(",") if kv)}
    R = evaluate(a.exp, a.n, a.agents, solve, "family" if a.exp == "B" else "terminal")
    print(f"scripted policies, {a.agents} agents, {a.n} mazes per split" + (f", door solve probability {solve}" if solve else ""))
    print("| split | policy | team success | agent success | successful strategies / min(N,S) | unique terminals | unique root branches |\n|---|---|---|---|---|---|---|")
    for s, d in R.items():
        for pol in ("random", "assign", "same"):
            print(f"| {s} | {pol} | {d[pol + '/team_success']:.3f} | {d[pol + '/mean_success']:.3f} | {d[pol + '/coverage']:.3f} | {d[pol + '/uniq_terminals']:.2f} | {d[pol + '/uniq_branches']:.2f} |")
