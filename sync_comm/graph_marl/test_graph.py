"""Checks for the maze environment, the objectives and the lock-step harness (no model needed). Run: python test_graph.py"""
import asyncio, json, random
import numpy as np
from graph_env import Maze, Walker, team_metrics, parse_int, make_problem, MATH_PARAMS
from objectives import group_advantages, team_score
from specs import val_specs, train_spec
import scripted


def walk_to(maze, w, term):
    """Move walker w along the tree path to terminal index `term`, solving doors."""
    path, i = [], maze.terminals[term]
    while i is not None:
        path.append(i); i = maze.nodes[i]["parent"]
    for nxt in reversed(path[:-1]):
        n = maze.nodes[w.pos]
        if n["gate"] and w.pos not in w.unlocked:
            assert "Correct" in maze.act(w, "submit_answer", {"answer": str(n["gate"]["ans"])})
        maze.act(w, "move", {"room_id": maze.nodes[nxt]["id"]})
    return w


def test_structure():
    m = Maze(dict(seed=1, B=3, H=2, L=3, exits=3))
    assert len(m.nodes) == 49 and len(m.terminals) == 9 and len(m.exits) == 3 and m.budget_moves == 10
    assert len({n["id"] for n in m.nodes}) == 49
    assert Maze(dict(seed=1, exits=3)).exits == m.exits and [n["id"] for n in Maze(dict(seed=1, exits=3)).nodes] == [n["id"] for n in m.nodes]     # deterministic
    assert [n["id"] for n in Maze(dict(seed=2)).nodes] != [n["id"] for n in m.nodes]                                                            # ids differ per episode
    assert len(Maze(dict(seed=1, H=3)).terminals) == 27 and Maze(dict(seed=1, H=3)).budget_moves == 14
    assert len(Maze(dict(seed=1, B=4)).terminals) == 16
    sizes = {len(Maze(dict(seed=s, irregular=[2, 3, 4])).terminals) for s in range(40)}
    assert len(sizes) > 3 and min(sizes) >= 4 and max(sizes) <= 16
    # exits are uniform over terminals
    c = np.zeros(9)
    for s in range(3000):
        for t in Maze(dict(seed=s, exits=1)).exits: c[Maze(dict(seed=s, exits=1)).nodes[t]["term"]] += 1
    assert c.min() > 250 and c.max() < 420, c


def test_budget_one_terminal_only():
    m = Maze(dict(seed=5, exits=1))
    bad = next(t for t in range(9) if m.terminals[t] not in m.exits)
    w = walk_to(m, Walker(m), bad)
    assert not w.success and w.moves == 2 and w.terms == [bad]
    # two moves left: cannot reach any other terminal (nearest sibling is 8 moves away)
    for _ in range(2):
        n = m.nodes[w.pos]; m.act(w, "move", {"room_id": m.nodes[n["parent"]]["id"]})
    assert w.done and w.end == "moves" and not w.success
    good = m.nodes[next(iter(m.exits))]["term"]
    w = walk_to(m, Walker(m), good)
    assert w.success and w.done and w.end == "exit"


def test_invalid_actions_cost_no_move():
    m = Maze(dict(seed=5)); w = Walker(m)
    assert "not adjacent" in m.act(w, "move", {"room_id": "1"}) and w.moves == m.budget_moves and w.invalid == 1
    assert "Unknown tool" in m.act(w, "fly", {}) and w.invalid == 2
    assert "Adjacent rooms" in m.act(w, "look", {}) and w.moves == m.budget_moves


def test_math_gates():
    assert parse_int("1,234") == 1234 and parse_int(" = 42.0 ") == 42 and parse_int("-7") == -7 and parse_int("abc") is None
    rng = random.Random(0)
    for fam in ("add", "mul", "mod"):
        for _ in range(200):
            q, a = make_problem(fam, rng, MATH_PARAMS["train"][fam])
            assert a == eval(q.replace("^", "**").replace(" mod ", " % ")), (q, a)
    m = Maze(dict(seed=7, extra_moves=3, math=dict(gates=1)))
    assert sorted(m.branch_family) == ["add", "mod", "mul"] and m.gates_per_path == 2
    assert {tuple(Maze(dict(seed=s, math=dict())).branch_family) for s in range(30)} == {("add", "mod", "mul"), ("add", "mul", "mod"), ("mod", "add", "mul"), ("mod", "mul", "add"), ("mul", "add", "mod"), ("mul", "mod", "add")}
    w = Walker(m)
    assert all(f"path with" in m.describe(w) for _ in range(1))
    # reach the first door, try to pass while locked, answer wrong (costs a move), then right
    n = m.nodes[m.root]; first = n["kids"][0]
    m.act(w, "move", {"room_id": m.nodes[first]["id"]}); m.act(w, "move", {"room_id": m.nodes[m.nodes[first]["kids"][0]]["id"]})
    g = m.nodes[w.pos]; assert g["gate"] and "locked door" in m.describe(w)
    before = w.moves
    assert "locked" in m.act(w, "move", {"room_id": m.nodes[g["kids"][0]]["id"]}) and w.moves == before
    assert "Incorrect" in m.act(w, "submit_answer", {"answer": str(g["gate"]["ans"] + 1)}) and w.moves == before - 1
    assert "Correct" in m.act(w, "submit_answer", {"answer": str(g["gate"]["ans"])}) and w.pos in w.unlocked
    # a full path with both doors solved succeeds; family label = the branch's family
    w = walk_to(m, Walker(m), 0)
    assert w.success and w.summary(m)["family"] == m.branch_family[0] and len(w.solved) == 2
    # easy-blocked: no exit under the add branch; forced branch: one root branch of the asked family; compositional: second door differs
    mb = Maze(dict(seed=7, math=dict(), block_families=["add"]))
    assert all(mb.branch_family[mb.nodes[t]["branch"]] != "add" for t in mb.exits) and len(mb.exits) == 6
    mf = Maze(dict(seed=7, root_B=1, math=dict(families=["mul"])))
    assert mf.n_branches == 1 and mf.branch_family == ["mul"] and len(mf.terminals) == 3
    mc = Maze(dict(seed=7, math=dict(compositional=True)))
    assert all(n["gate"]["fam"] != mc.branch_family[n["branch"]] for n in mc.nodes if n["gate"] and n["depth"] == 1)
    assert all(n["gate"]["fam"] == mc.branch_family[n["branch"]] for n in mc.nodes if n["gate"] and n["depth"] == 0)


def test_objectives():
    m = Maze(dict(seed=3, exits="all"))
    def team(terms):
        return team_metrics(m, [walk_to(m, Walker(m), t).summary(m) if t is not None else Walker(m).summary(m) for t in terms])
    same, spread, half = team([0, 0, 0, 0]), team([0, 3, 6, 8]), team([0, 0, 4, None])
    assert same["team_success"] == 1 and same["coverage"] == 0.25 and same["uniq_terminals"] == 1 and same["overlap"] == 1.0
    assert spread["coverage"] == 1.0 and spread["uniq_branches"] == 3 and spread["overlap"] < 0.2
    assert half["mean_success"] == 0.75 and half["coverage"] == 0.5
    assert team_score(same, "team") == team_score(spread, "team") == 1.0                       # team reward is blind to diversity when every terminal is an exit
    assert team_score(same, "div", 0.5) == 0.625 and team_score(spread, "div", 0.5) == 1.0
    assert team_score(same, "poly") == 0.25 and team_score(spread, "poly") == 1.0 and abs(team_score(half, "poly") - 0.75 * 0.5) < 1e-9
    succ = [[1, 1, 1, 1], [1, 1, 1, 1], [1, 1, 1, 0]]
    adv, f = group_advantages([same, spread, half], succ, "team")
    assert np.allclose(adv, 0) and f == [1.0, 1.0, 1.0]                                        # no learning signal at all
    adv, f = group_advantages([same, spread, half], succ, "div", 0.5)
    assert adv[1][0] > 0 > adv[0][0] and np.allclose(adv.mean(), 0) and np.allclose(adv[1], adv[1][0])          # the spread team is pushed up, as one unit
    adv, _ = group_advantages([same, spread, half], succ, "ind")
    assert adv[2][3] < 0 and np.allclose(adv[0], adv[0][0]) and abs(adv.sum()) < 1e-9          # only the failing agent is pushed down
    # sparse exits: the non-exit visitor fails; coverage counts only successful strategies
    ms = Maze(dict(seed=3, exits=1)); ex = ms.nodes[next(iter(ms.exits))]["term"]; other = (ex + 1) % 9
    t = team_metrics(ms, [walk_to(ms, Walker(ms), x).summary(ms) for x in (ex, ex, other, other)])
    assert t["team_success"] == 1 and t["mean_success"] == 0.5 and t["coverage"] == 0.25 and t["uniq_terminals"] == 2


def test_scripted_reference():
    R = scripted.evaluate("A", 400, 4, {}, "terminal")
    assert abs(R["d1"]["assign/team_success"] - 4 / 9) < 0.07 and abs(R["d1"]["same/team_success"] - 1 / 9) < 0.05
    assert R["d1"]["same/team_success"] < R["d1"]["random/team_success"] < R["d1"]["assign/team_success"] + 0.05
    assert R["d9"]["assign/coverage"] == 1.0 and R["d9"]["same/coverage"] == 0.25 and R["b2"]["assign/team_success"] == 1.0


class FakeTok:
    """Character-level stand-in for the tokenizer: enough to run the harness without a model."""
    def encode(self, s, add_special_tokens=False): return [-1] if s == "<|im_end|>" else [ord(c) for c in s]
    def decode(self, ids, skip_special_tokens=False): return "".join(chr(i) for i in ids if i >= 0)
    def apply_chat_template(self, msgs, tools=None, add_generation_prompt=True, tokenize=True, enable_thinking=False):
        return self.encode(json.dumps(msgs) + json.dumps(tools))


def test_harness_lockstep_and_masks():
    from harness import run_team, parse_action
    assert parse_action('<tool_call>\n{"name": "move", "arguments": {"room_id": "12"}}\n</tool_call>') == ("move", {"room_id": "12"})
    assert parse_action("no call") is None and parse_action('<tool_call>{"name": "look"}</tool_call>') == ("look", {})
    junk = '<tool_call>\n{"name": "move", "arguments": {"room_id": "479"}}\n cylindrical.'
    assert parse_action(junk, lenient=True) == ("move", {"room_id": "479"}) and parse_action(junk, lenient=False) is None
    assert parse_action('<tool_call>\n{"name": "move", "arguments": {"room_id": "12"}}\n</tool_call>', lenient=False) == ("move", {"room_id": "12"})
    tok, spec = FakeTok(), train_spec("A", "full", 11)
    maze = Maze(spec)

    async def gen(key, ids, max_tokens):       # scripted "model": reads its own prompt, always takes the first forward room of agent-index order
        text = tok.decode(ids); k = int(key.split("-a")[1])
        last = text[text.rfind("Room "):]
        adj = [x.strip() for x in last.split("Adjacent rooms:")[1].split(". Moves left")[0].split(",")]
        fwd = [x.split(" ")[0] for x in adj if "you came from" not in x]
        out = f'<tool_call>\n{{"name": "move", "arguments": {{"room_id": "{fwd[k % len(fwd)]}"}}}}\n</tool_call>'
        return tok.encode(out), [-0.5] * len(out)

    r = asyncio.run(run_team(tok, gen, {**spec, "tokens": 10**6, "turn_tokens": 200}, N=4, key="x", resp_cap=10**6))      # the fake tokenizer is character-level
    assert r["team"]["team_success"] == 1.0 and r["team"]["mean_success"] == 1.0 and r["team"]["uniq_branches"] == 3 and r["team"]["rounds"] == 8
    for a in r["agents"]:
        assert len(a["seq"]) == len(a["mask"]) and sum(a["mask"]) == len(a["lps"]) == a["gen_tokens"] and a["turns"] == 8
        gen_text = tok.decode([t for t, m in zip(a["seq"], a["mask"]) if m])
        assert gen_text.count("<tool_call>") == 8 and "tool_response" not in gen_text           # the mask marks exactly the policy's own tokens
    # communication: a message posted in round r is delivered after the round and announced in the tool result
    async def gen2(key, ids, max_tokens):
        k = int(key.split("-a")[1]); text = tok.decode(ids)
        if k == 0 and "Message sent" not in text: out = '<tool_call>\n{"name": "message", "arguments": {"agent_id": "all", "text": "I take the first room"}}\n</tool_call>'
        elif k == 1 and "unread message" in text[-120:]: out = '<tool_call>\n{"name": "read_messages", "arguments": {}}\n</tool_call>'
        else: return await gen(key, ids, max_tokens)
        return tok.encode(out), [0.0] * len(out)
    r = asyncio.run(run_team(tok, gen2, {**spec, "tokens": 10**6, "turn_tokens": 200}, N=4, key="x", comm=True, resp_cap=10**6))
    t1 = " ".join(t["content"] for t in r["agents"][1]["transcript"] if t["role"] == "tool")
    assert "You have 1 unread message" in t1 and "agent_1: I take the first room" in t1 and r["messages"][0]["frm"] == 0 and r["team"]["n_msg"] == 0.25


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
