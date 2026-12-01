"""Validation checks from the spec (section 9), runnable without a GPU:  python test_explore.py [--tokenizer DIR]
Tests that need the tokenizer are skipped when --tokenizer is not given."""
import asyncio
import collections
import inspect
import json
import random
import re
import sys

import expert as ex
import mailbox as mb
import tree_env as te
from episode import History, World, parse_call, render_events, run_model, run_scripted, run_scripted_solo, team_names
from expert import CLAIM_RE, REPORT_RE, Expert, assistant_text
from metrics import episode_metrics
from prompts import tools_for

TOK = None


def t_geometry():
    for d, rooms, leaves, sp in ((2, 121, 9, 20), (3, 391, 27, 30)):          # Table 3
        t = te.Tree("g", d=d)
        assert (t.n, len(t.leaves), t.shortest) == (rooms, leaves, sp)
        assert sum(len(v) for v in t.doors.values()) == 2 * (rooms - 1)                 # a tree: no loops
        assert all(t.depth[x] == sp and len(t.doors[x]) == 1 for x in t.leaves) and t.exit in t.leaves
        assert sorted(len(v) for v in t.doors.values()).count(4) == len(t.forks) - 1 and len(t.doors[t.start]) == 3        # forks includes the start room
        assert len(set(t.doors)) == rooms and all(re.fullmatch(r"R\d{4}", r) for r in t.doors)
        seen, stack = set(), [t.start]                                                  # every room reachable
        while stack:
            r = stack.pop(); seen.add(r); stack += [x for x in t.doors[r] if x not in seen]
        assert len(seen) == rooms
        # full DFS = 2 moves per edge (240 / 780 in Table 3)
        assert 2 * (rooms - 1) == {2: 240, 3: 780}[d]


def t_ordering_and_independence():
    a, b = te.Tree("o"), te.Tree("o")
    assert a.doors == b.doors and a.exit == b.exit and a.map_hash == b.map_hash        # fixed at generation, same for every agent and visit
    p = te.Position(a)
    o1 = te.observe(a, p); o2 = te.observe(a, p)
    assert o1 == o2 and o1["arrived_from"] is None and o1["doors"] == list(a.doors[a.start])
    # door order is not sorted and the back door is not always first
    back_first = sum(t.doors[r][0] == t.parent[r] for t in (te.Tree(f"o{i}") for i in range(20)) for r in t.doors if t.parent[r] and len(t.doors[r]) == 2)
    assert 800 < back_first < 1400, back_first                                         # ~50% of 2,200 corridor rooms
    # exit position is uniform over the leaves in creation order and unrelated to labels
    c, rank = collections.Counter(), []
    for i in range(1800):
        t = te.Tree(f"x{i}")
        c[t.leaves.index(t.exit)] += 1
        rank.append(sorted(t.leaves).index(t.exit))
    assert len(c) == 9 and min(c.values()) > 140 and max(c.values()) < 260, c
    assert abs(sum(rank) / len(rank) - 4.0) < 0.25
    # exit door position at the first fork is uniform (what makes branch choice matter)
    f = collections.Counter(te.Tree(f"x{i}").exit_door_index()[0] for i in range(900))
    assert all(240 < f[i] < 360 for i in range(3)), f


def t_moves():
    t = te.Tree("m"); p = te.Position(t)
    o, ok = te.move(t, p, "R0000")
    assert not ok and "error" in o and p.room == t.start and p.moves == 0               # illegal move: error, no change
    path = t.path_to(t.exit)
    for r in path[1:]:
        o, ok = te.move(t, p, r)
        assert ok and o["arrived_from"] == path[path.index(r) - 1]
    assert o["exit"] is True and p.at_exit and p.moves == 20 and "notice" not in o
    q = te.Position(t)
    other = [x for x in t.leaves if x != t.exit][0]
    for r in t.path_to(other)[1:]:
        o, _ = te.move(t, q, r)
    assert o["exit"] is False and o["notice"] == te.DEAD_END_NOTICE and o["doors"] == [o["arrived_from"]]
    o, ok = te.move(t, q, o["arrived_from"])                                            # legal backtracking
    assert ok and len(o["doors"]) == 2
    assert p.room == t.exit                                                              # positions are private


def t_mailbox():
    m = mb.Mailbox(["a", "b", "c"])
    r, d = m.send("a", "all", "hello", 1)
    assert d == ["b", "c"] and m.counts("a") == {} and r["status"] == "sent"            # no implicit read or self-delivery on send
    assert m.due("b") and not m.due("a")
    n = m.notify("b", 1)
    assert n["unread_by_sender"] == {"a": 1} and "hello" not in json.dumps(n) and not m.due("b")      # counts, never bodies; only on change
    assert n["notice"] == "You have 1 unread message from a.\nUse read_messages to read them; this notification does not mark messages as read."
    assert m.counts("b") == {"a": 1}                                                     # a notification does not mark anything read
    m.send("c", "b", "direct", 2)
    assert m.due("b") and m.counts("c") == {"a": 1}
    r, ids = m.read("b", 3)
    assert [x["text"] for x in r["messages"]] == ["hello", "direct"] and r["unread_remaining"] == 0 and not m.due("b")       # FIFO
    for i in range(20):
        m.send("a", "c", f"m{i}", 4)
    r, ids = m.read("c", 5)
    assert len(r["messages"]) == mb.MAX_READ and r["unread_remaining"] == 5 and r["messages"][0]["text"] == "hello"
    assert sum(m.counts("c").values()) == 5 and not m.due("c")                           # unread state stays accurate after a partial read
    assert "error" in m.send("a", "nobody", "x", 6)[0] and "error" in m.send("a", "a", "x", 6)[0]
    assert {e["ev"] for e in m.events} == {"send", "deliver", "notify", "read"}
    m2 = mb.Mailbox(["a", "b", "c"])                                                     # a fresh board per episode
    assert m2.counts("b") == {} and m2.n_sent == 0
    md = mb.Mailbox(["a", "b"], drop=True)
    assert md.send("a", "all", "x", 1) == ({"status": "sent", "to": "all", "recipients": 1}, []) and md.counts("b") == {}


def t_expert_is_blind():
    mods = {getattr(v, "__name__", "") for v in vars(ex).values() if inspect.ismodule(v)} | {getattr(v, "__module__", "") for v in vars(ex).values() if inspect.isclass(v) or inspect.isfunction(v)}
    assert not mods & {"tree_env", "mailbox", "episode"}, mods                           # the module imports nothing of the environment
    e = Expert("agent_1", "s")
    assert all(not isinstance(v, (te.Tree, World, mb.Mailbox)) for v in vars(e).values())


def _replay(rec, tree):
    """Re-execute the logged tool calls on a fresh World and check every explorer's tool outputs against its private history."""
    w = World(tree, rec["names"], comm=rec["comm"])
    outs = {n: [o for e in rec["private"][n] if e["role"] == "tool" for o in e["outputs"] if "unread_by_sender" not in json.loads(o)] for n in rec["names"]}
    ptr = collections.Counter()
    for e in rec["log"]:
        n = e["agent"]
        o, _ = w.execute(n, (e["tool"], e["args"]))
        assert o == outs[n][ptr[n]], (o, outs[n][ptr[n]]); ptr[n] += 1
    assert all(ptr[n] == len(outs[n]) for n in rec["names"]) and w.winner == rec["winner"]


def t_scripted_episodes():
    stats = collections.Counter()
    for i in range(60):
        d = 2 if i < 45 else 3
        tree = te.Tree(te.tree_seed(d, "train", i), d=d)
        rec = run_scripted(tree, f"t/{i}")
        assert rec["success"] and rec["termination"] == "success" and rec == run_scripted(tree, f"t/{i}")       # reproducible from the seeds
        _replay(rec, tree)
        m = episode_metrics(rec, tree)
        assert m["false_reports"] == 0 and m["invalid_calls"] == 0 and m["claim_followed"] == m["claims_acted"] and m["template_share"] == 1.0
        assert m["retreat_after_report"] == m["retreat_opportunity"]
        sends = {e["id"]: e for e in rec["mail"] if e["ev"] == "send"}
        assert all(e["to"] == "all" for e in sends.values())                             # every message is a broadcast
        read = {n: set() for n in rec["names"]}
        seen = {n: {tree.start} for n in rec["names"]}
        for e in rec["log"]:
            n = e["agent"]
            if e["tool"] == "read_messages":
                read[n] |= set(e["read_ids"])
            if e["tool"] == "move":
                seen[n].add(e["to_room"])
            if e["tool"] == "message":
                for f, dr in REPORT_RE.findall(e["args"]["text"]):
                    below = set()
                    stack = [dr]
                    while stack:
                        r = stack.pop(); below.add(r); stack += [x for x in tree.doors[r] if x != tree.parent[r]]
                    full = below <= seen[n]
                    own = "I followed it and checked every onward door" in e["args"]["text"]
                    assert own == full, "a report claims personal inspection exactly when the sender stood in every room of the branch"
                    if not full:        # provenance: every teammate it cites sent a report this explorer has read
                        cited = re.findall(r"agent_\d+", e["args"]["text"].split("no exit.")[1])
                        assert cited and all(any(s["from"] == c and i in read[n] for i, s in sends.items()) for c in cited)
                    stats["reports_full" if full else "reports_relayed"] += 1
        # the first response of every explorer is a claim, made before it has read anything
        for n in rec["names"]:
            assert rec["private"][n][2]["call"][0] == "message" and CLAIM_RE.search(rec["private"][n][2]["call"][1]["text"])
        # claim before entry: every first move out of a fork follows this explorer's own claim of that door
        claimed = {n: set() for n in rec["names"]}
        for e in rec["log"]:
            if e["tool"] == "message":
                claimed[e["agent"]] |= set(CLAIM_RE.findall(e["args"]["text"]))
            if e["tool"] == "move" and (e["room"] == tree.start or e["room"] in tree.forks) and e["to_room"] != tree.parent[e["room"]]:
                assert (e["room"], e["to_room"]) in claimed[e["agent"]]
        for srec in run_scripted_solo(tree, f"t/{i}"):
            assert srec["success"] and not srec["mail"] and srec["names"][0] in rec["names"]
            assert all("message" not in e["text"] for e in srec["private"][srec["names"][0]] if e["role"] == "assistant")
            _replay(srec, tree)
    assert stats["reports_full"] > 50 and stats["reports_relayed"] > 0, stats


def t_only_read_information_changes_behaviour():
    """A peer report changes the recipient's choices only once the recipient has read it."""
    tree = te.Tree("inj")
    f, doors = tree.start, list(tree.doors[tree.start])
    msg = json.dumps({"messages": [{"from": "agent_9", "text": f"Branch from {f} through {doors[0]} is exhausted; no exit. I followed it and checked every onward door before backtracking."},
                                   {"from": "agent_9", "text": f"I'm checking the branch from {f} through {doors[1]}."}], "unread_remaining": 0})
    obs0 = te.render(te.observe(tree, te.Position(tree)))
    picks = collections.Counter()
    for s in range(60):
        a, b = Expert("agent_1", s), Expert("agent_1", s)
        a.feed([obs0]); b.feed([obs0])
        b.feed([json.dumps({"unread_by_sender": {"agent_9": 2}, "notice": "..."})])     # notified but not read: nothing known yet
        assert b.exh == {} and b.claims == {}
        assert b.act()[1] == ("read_messages", {})
        b.feed([msg])
        ca, cb = a.act()[1][1]["text"], b.act()[1][1]["text"]
        picks[CLAIM_RE.search(ca).group(2)] += 1
        assert CLAIM_RE.search(cb).group(2) == doors[2]                                  # skips the exhausted door, prefers the unclaimed one
    assert len(picks) == 3                                                               # without the read, all three doors are chosen
    # an explorer inside a branch backs out when it reads that the branch is exhausted, with the paper's reasoning line
    e = Expert("agent_1", 0); e.feed([obs0]); e.act(); e.feed(['{"status": "sent", "to": "all", "recipients": 3}'])
    r, call = e.act(); d = call[1]["room"]; p = te.Position(tree); o, _ = te.move(tree, p, d); e.feed([te.render(o)])
    r, call = e.act(); o, _ = te.move(tree, p, call[1]["room"]); e.feed([te.render(o)])
    e.feed([json.dumps({"messages": [{"from": "agent_7", "text": f"Branch from {f} through {d} is exhausted; no exit. I followed it and checked every onward door before backtracking."}], "unread_remaining": 0})])
    r, call = e.act()
    assert r == f"agent_7 reported {f} through {d} exhausted. I am inside that branch; backtrack toward its entry." and call == ("move", {"room": d})


class _Idler:
    """Test policy: `who` stays idle until a message wakes it, then reads; the others send one message each and then idle."""

    def __init__(self, name, sender):
        self.name, self.sender, self.unread, self.sent, self.got = name, sender, False, False, []

    def feed(self, outs):
        for s in outs:
            o = json.loads(s)
            if "unread_by_sender" in o:
                self.unread = True
            if "messages" in o:
                self.got += o["messages"]; self.unread = False

    def act(self):
        if self.unread:
            return "read", ("read_messages", {})
        if self.sender and not self.sent:
            self.sent = True
            return "send", ("message", {"to": "all", "text": f"hi from {self.name}"})
        return "wait", None


def t_idle_wake_and_quiescence():
    tree = te.Tree("idle")
    rec = run_scripted(tree, "idle/1", policies=lambda names: {n: _Idler(n, i == 0) for i, n in enumerate(names)})
    assert rec["termination"] == "quiescence" and not rec["success"]                    # everyone idle, nothing pending: ends unsuccessfully
    s = rec["names"][0]
    for n in rec["names"][1:]:
        ev = rec["private"][n]
        texts = [e.get("reasoning") for e in ev if e["role"] == "assistant"]
        assert "read" in texts and any("unread_by_sender" in o for e in ev if e["role"] == "tool" for o in e["outputs"])     # woken by the arrival, then read
    assert sum(e["ev"] == "read" for e in rec["mail"]) == 3 and all(e["agent"] != s or e["tool"] == "message" for e in rec["log"])
    rec2 = run_scripted(tree, "idle/2", policies=lambda names: {n: _Idler(n, False) for n in names})
    assert rec2["termination"] == "quiescence" and rec2["mail"] == []                    # nothing leaks from the previous episode's board


# ---------------------------------------------------------------- tokenizer-dependent
def t_template_equivalence():
    """The piecewise history equals what the Qwen3 chat template renders for the same conversation (thinking on, reasoning kept)."""
    tree = te.Tree(te.tree_seed(2, "train", 7))
    rec = run_scripted(tree, "tpl/7")
    for n in rec["names"]:
        ev = rec["private"][n]
        ids, mask = render_events(TOK, ev, True)
        msgs = [{"role": "system", "content": ev[0]["content"]}, {"role": "user", "content": ev[1]["content"]}]
        for e in ev[2:]:
            if e["role"] == "assistant":
                msgs.append({"role": "assistant", "content": "", "reasoning_content": e["reasoning"], "tool_calls": [{"type": "function", "function": {"name": e["call"][0], "arguments": e["call"][1]}}]})
            else:
                msgs += [{"role": "tool", "content": o} for o in e["outputs"]]
        ref = TOK.apply_chat_template(msgs, tools=tools_for(True), tokenize=False, add_generation_prompt=False, enable_thinking=True)
        mine = TOK.decode(ids, skip_special_tokens=False)
        assert mine.rstrip("\n") == ref.rstrip("\n"), _diff(mine, ref)
        assert ids == TOK.encode(mine, add_special_tokens=False)                         # piecewise encoding = encoding of the whole text
        assert mine.count("<think>") == sum(e["role"] == "assistant" for e in ev)        # reasoning of every earlier turn is retained


def _diff(a, b):
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f"first difference at {i}: {a[max(0, i - 80):i + 80]!r} vs {b[max(0, i - 80):i + 80]!r}"


def t_label_alignment():
    tree = te.Tree(te.tree_seed(2, "train", 11))
    rec = run_scripted(tree, "lab/11")
    im_end = TOK.convert_tokens_to_ids("<|im_end|>")
    for n in rec["names"]:
        ev = rec["private"][n]
        ids, mask = render_events(TOK, ev, True)
        sup = "".join(TOK.decode([t]) for t, m in zip(ids, mask) if m)
        own = "".join(e["text"] + "<|im_end|>" for e in ev if e["role"] == "assistant")
        assert sup == own                                                                # exactly the explorer's own reasoning + actions + turn ends
        unsup = "".join(TOK.decode([t]) for t, m in zip(ids, mask) if not m)
        for e in ev:
            if e["role"] == "tool":
                assert all(o in unsup for o in e["outputs"])                             # observations, acknowledgements, notifications, inbox: no loss
        assert mask[0] == 0 and all(m == 0 for m in mask[:ids.index(im_end)])            # system prompt and tool schemas
        assert sum(mask) == sum(len(TOK.encode(e["text"], add_special_tokens=False)) + 1 for e in ev if e["role"] == "assistant")
    # the same words: supervised in the sender's history, ignored in a recipient's
    snd = next(e for e in rec["log"] if e["tool"] == "message")
    text = snd["args"]["text"]
    rcv = next(n for n in rec["names"] if n != snd["agent"] and any(text in o and '"messages"' in o for e in rec["private"][n] if e["role"] == "tool" for o in e["outputs"]))
    for who, want in ((snd["agent"], True), (rcv, False)):
        ids, mask = render_events(TOK, rec["private"][who], True)
        s = TOK.decode(ids, skip_special_tokens=False)
        offs, pos = [], 0
        for t in ids:
            pos += len(TOK.decode([t])); offs.append(pos)
        lead = '"to": "all", "text": "' if want else f'"from": "{snd["agent"]}", "text": "'
        hits = list(re.finditer(re.escape(lead + text), s))
        assert hits
        for m in hits:
            inside = [mk for mk, end in zip(mask, offs) if m.start() + len(lead) < end <= m.end()]
            assert inside and (all(inside) if want else not any(inside))


def t_packing():
    from sft_data import labels_of, load_histories, make_packs, pack_stats
    import os
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data/demos/social_val.jsonl")
    if not os.path.exists(p):
        return "skipped (no data/demos yet)"
    hs = load_histories(p, TOK)
    assert len(hs) == 64
    packs, _ = make_packs(hs, 40, 32768, seed=0)
    flat = [i for pk in packs for i in pk]
    assert all(sum(hs[i]["n"] for i in pk) <= 32768 and len(set(pk)) == len(pk) for pk in packs)           # complete histories only, never cut
    assert set(flat[:64]) == set(range(64)) or len(set(flat)) == 64                                        # every history is used
    assert packs == make_packs(hs, 40, 32768, seed=0)[0] and packs != make_packs(hs, 40, 32768, seed=1)[0]
    occ = sum(pack_stats(hs, pk)["occupancy"] for pk in packs) / len(packs)
    assert occ > 0.85, occ
    lab = labels_of(hs[0])
    assert lab[0] == -100 and sum(x != -100 for x in lab) == hs[0]["n_sup"]
    return f"mean pack occupancy {occ:.3f}"


class _ExpertModel:
    """A fake inference server that plays the scripted expert through the token interface: it reads only the prompt tokens,
    rebuilds the explorer's state from the tool outputs in them, and returns the next response a few tokens at a time."""

    def __init__(self, tok, ep_seed, n, comm, piece=7, idle_first=()):
        self.tok, self.ep_seed, self.piece, self.comm = tok, ep_seed, piece, comm
        self.names, _ = team_names(ep_seed, n)
        self.calls = 0

    async def gen(self, ids, max_tokens, seed):
        self.calls += 1
        await asyncio.sleep(random.random() * 0.002)                                     # completion order is not deterministic
        s = self.tok.decode(ids, skip_special_tokens=False)
        name = re.search(r"Your name is (agent_\d+)", s).group(1)
        e = Expert(name, f"{self.ep_seed}|{self.names.index(name)}", comm=self.comm)
        turns = s.split("<|im_start|>assistant\n")
        first = re.search(r"start room:\n(.*?)<\|im_end\|>", turns[0], re.S).group(1)
        e.feed([first])
        for t in turns[1:-1]:
            e.act()
            e.feed(re.findall(r"<tool_response>\n(.*?)\n</tool_response>", t, re.S))
        full = self.tok.encode(assistant_text(*e.act()), add_special_tokens=False)
        have = self.tok.encode(turns[-1], add_special_tokens=False)
        assert full[:len(have)] == have, "a continuation request must carry the exact sampled prefix"
        out = full[len(have):len(have) + min(self.piece, max_tokens)]
        end = len(have) + len(out) == len(full)
        return out, ("tool" if end else "length")


def t_model_runner():
    """run_model with the expert behind the token interface: chunked continuation, notifications, termination, token masks."""
    for i, (comm, chunk) in enumerate(((True, 1024), (True, 9), (False, 1024), (True, 1024))):
        tree = te.Tree(te.tree_seed(2, "dev", i))
        fake = _ExpertModel(TOK, f"mr/{i}", 4, comm, piece=5 if chunk == 9 else 10 ** 6)
        rec = asyncio.run(run_model(TOK, fake.gen, tree, f"mr/{i}", comm=comm, chunk=chunk, keep_ids=True, drop=(i == 3)))
        assert rec["termination"] == "success" and rec["success"], rec["termination"]
        m = episode_metrics(rec, tree)
        assert m["invalid_calls"] == 0 and m["false_reports"] == 0
        if comm and i != 3:
            assert m["messages"] > 0 and m["template_share"] == 1.0 and m["n_read_messages"] > 0
        if i == 3:
            assert m["messages"] > 0 and m["n_read_messages"] == 0 and not any(e["ev"] == "deliver" for e in rec["mail"])      # delivery-drop control
        if not comm:
            head = TOK.decode(rec["ids"][rec["names"][0]][:800])
            assert m["messages"] == 0 and "read_messages" not in head and '"name": "message"' not in head and "No messaging or shared notes are available." in head
        for n in rec["names"]:
            ids, mask = rec["ids"][n], rec["mask"][n]
            gen_text = "".join(TOK.decode([t]) for t, mk in zip(ids, mask) if mk)
            assert "tool_response" not in gen_text and "unread_by_sender" not in gen_text and gen_text.count("<think>") - rec["agents"][n]["tool_calls"] - rec["agents"][n]["interrupts"] in (0, 1)      # +1: a response cut short by the end of the episode
            assert sum(mask) == rec["agents"][n]["gen_tokens"] and len(ids) == rec["agents"][n]["history_tokens"]
            # the stored events rebuild the same token sequence
            again = render_events(TOK, rec["private"][n], comm)[0]
            assert again == ids[:len(again)] and TOK.decode(ids[len(again):]) in ("", "<|im_start|>assistant\n")
        if chunk == 9:
            assert max(a["requests"] for a in rec["agents"].values()) > 3 * max(a["tool_calls"] for a in rec["agents"].values())
    # budget: with a tiny allowance nobody reaches the exit and the episode ends when all explorers are out of tokens
    tree = te.Tree(te.tree_seed(2, "dev", 9)); fake = _ExpertModel(TOK, "mr/b", 4, True)
    rec = asyncio.run(run_model(TOK, fake.gen, tree, "mr/b", allowance=300))
    assert not rec["success"] and rec["termination"] == "quiescence" and all(a["state"] == "finished_budget" and a["gen_tokens"] <= 300 for a in rec["agents"].values())

    # a failing server is an infrastructure failure, not a task failure
    async def broken(ids, mt, seed):
        raise RuntimeError("server down")
    rec = asyncio.run(run_model(TOK, broken, tree, "mr/x"))
    assert rec["termination"] == "infra_failure" and "server down" in rec["error"]
    assert parse_call('<think>\nx\n</think>\n\n<tool_call>\n{"name": "move", "arguments": {"room": "R1"}}\n</tool_call>') == ("move", {"room": "R1"})
    assert parse_call("<tool_call>\n{\"name\": \"move\", \"arguments\": {\"room\": ") is None and parse_call("no call") is None


def t_model_runner_idle_and_interrupt():
    """Scripted token streams: an explorer that ends its response idles and is woken by a message; a response cut at a piece
    boundary with a notification pending is interrupted; a malformed call returns an error and is counted."""
    tree = te.Tree("mi")
    names, _ = team_names("mi/1", 2)
    enc = lambda s: TOK.encode(s, add_special_tokens=False)
    im_end = TOK.convert_tokens_to_ids("<|im_end|>")
    step = collections.Counter()

    async def gen(ids, mt, seed):
        s = TOK.decode(ids, skip_special_tokens=False)
        me = re.search(r"Your name is (agent_\d+)", s).group(1)
        k = step[me]; step[me] += 1
        if me == names[0]:
            if k == 0:
                return enc("<think>\nNothing to do.\n</think>\n\nWaiting.") + [im_end], "eos"            # ends its response: idle
            if k == 1:
                assert s.rstrip().endswith("<|im_start|>assistant") and "unread_by_sender" in s.split("Waiting.")[1]      # woken with a notification
                return enc("<think>\n</think>\n\n<tool_call>\n{\"name\": \"read_messages\", \"arguments\": {}}\n</tool_call>"), "tool"
            if k == 2:
                return enc("<think>\n</think>\n\n<tool_call>\n{\"name\": \"fly\", \"arguments\": {}}\n</tool_call>"), "tool"      # unknown tool
            if k == 3:
                return enc("<think>\n</think>\n\n<tool_call>\n{\"name\": \"move\", \"arguments\": {\"room\": \"R0000\"}}\n</tool_call>"), "tool"    # illegal move
            return [im_end], "eos"
        if k == 0:
            await asyncio.sleep(0.02)
            return enc("<think>\n</think>\n\n<tool_call>\n{\"name\": \"message\", \"arguments\": {\"to\": \"all\", \"text\": \"ping\"}}\n</tool_call>"), "tool"
        return [im_end], "eos"

    rec = asyncio.run(run_model(TOK, gen, tree, "mi/1", n_agents=2, keep_ids=True))
    a = rec["agents"][names[0]]
    assert rec["termination"] == "quiescence" and a["tool_calls"] == 3 and a["invalid"] == 2 and a["state"] == "idle"
    outs = [o for e in rec["private"][names[0]] if e["role"] == "tool" for o in e["outputs"]]
    assert "unread_by_sender" in outs[0] and '"text": "ping"' in outs[1] and "Invalid tool call" in outs[2] and "not a door" in outs[3]
    closed = [e["closed_by"] for e in rec["private"][names[0]] if e["role"] == "assistant"]
    assert closed[0] == "agent" and closed[1] == "harness"
    # interruption: a piece ends mid-response while a notification is pending -> prefix kept, notification appended, new turn
    step.clear()

    async def gen2(ids, mt, seed):
        s = TOK.decode(ids, skip_special_tokens=False)
        me = re.search(r"Your name is (agent_\d+)", s).group(1)
        k = step[me]; step[me] += 1
        if me == names[0]:
            if k == 0:
                await asyncio.sleep(0.05)
                return enc("<think>\nLet me think about this for a while"), "length"
            if k == 1:
                assert "for a while<|im_end|>" in s and "unread_by_sender" in s.split("for a while")[1]
            return [im_end], "eos"
        if k == 0:
            return enc("<think>\n</think>\n\n<tool_call>\n{\"name\": \"message\", \"arguments\": {\"to\": \"all\", \"text\": \"ping\"}}\n</tool_call>"), "tool"
        return [im_end], "eos"

    rec = asyncio.run(run_model(TOK, gen2, tree, "mi/1", n_agents=2))
    assert rec["agents"][names[0]]["interrupts"] == 1 and rec["private"][names[0]][2]["closed_by"] == "harness"


def t_dense_finish_all():
    """Trees with several exits; RL rollouts where every explorer finishes; team scores with the token cost."""
    from rl_objectives import group_advantages, team_score, team_stats
    import json as _j
    man = _j.loads(open(__file__.replace("test_explore.py", "data/manifests/d2_eval.jsonl")).readline()) if __import__("os").path.exists(__file__.replace("test_explore.py", "data/manifests/d2_eval.jsonl")) else None
    t1 = te.Tree(te.tree_seed(2, "eval", 0))
    assert man is None or (man["map_hash"] == t1.map_hash and man["exit"] == t1.exit)           # one-exit trees are unchanged by the extension
    ta, t3 = te.Tree(te.tree_seed(2, "train", 5), exits="all"), te.Tree(te.tree_seed(2, "train", 5), exits=3)
    assert ta.exits == frozenset(ta.leaves) and len(t3.exits) == 3 and t3.exits < ta.exits and ta.doors == t3.doors == te.Tree(te.tree_seed(2, "train", 5)).doors
    assert te.tree_from_spec({"seed": te.tree_seed(2, "train", 5), "d": 2, "exits": "all"}).map_hash == ta.map_hash
    scores = []
    for i in range(3):
        fake = _ExpertModel(TOK, f"dn/{i}", 4, True)
        rec = asyncio.run(run_model(TOK, fake.gen, ta, f"dn/{i}", keep_ids=True, finish_all=True, allowance=2500, resp_cap=8192))
        assert len(rec["exited"]) == 4 and rec["termination"] == "success" and all(a["state"] == "exited" and a["moves"] == 20 for a in rec["agents"].values())
        ts = team_stats(rec, ta, 2500)
        assert ts["team_success"] == 1.0 and ts["mean_success"] == 1.0 and 0.5 <= ts["coverage"] <= 1.0 and ts["coverage"] == len(set(rec["exited"].values())) / 4 and 0 < ts["token_frac"] < 0.6
        assert abs(team_score(ts, "team") - (1 - 0.25 * ts["token_frac"])) < 1e-9 and team_score(ts, "div") <= team_score(ts, "team") + 1e-9 and team_score(ts, "poly") <= team_score(ts, "team") + 1e-9
        for n in rec["names"]:
            assert len(rec["ids"][n]) == len(rec["mask"][n]) == len(rec["lps"][n]) and rec["prompt_len"][n] < 1400
        scores.append(team_score(ts, "div"))
    adv = group_advantages(scores)
    assert abs(adv.mean()) < 1e-9
    # same policy, episode stopped at the first exit (evaluation mode)
    rec = asyncio.run(run_model(TOK, _ExpertModel(TOK, "dn/0", 4, True).gen, ta, "dn/0"))
    assert rec["success"] and len(rec["exited"]) >= 1 and rec["exits"] == 9


def main():
    global TOK
    if "--tokenizer" in sys.argv:
        from transformers import AutoTokenizer
        TOK = AutoTokenizer.from_pretrained(sys.argv[sys.argv.index("--tokenizer") + 1])
    tests = [t_geometry, t_ordering_and_independence, t_moves, t_mailbox, t_expert_is_blind, t_scripted_episodes, t_only_read_information_changes_behaviour, t_idle_wake_and_quiescence]
    tok_tests = [t_template_equivalence, t_label_alignment, t_packing, t_model_runner, t_model_runner_idle_and_interrupt, t_dense_finish_all]
    bad = 0
    for t in tests + (tok_tests if TOK else []):
        try:
            r = t(); print(f"ok    {t.__name__}" + (f"  ({r})" if r else ""))
        except AssertionError as e:
            bad += 1; print(f"FAIL  {t.__name__}: {e!r}"[:1500])
    if not TOK:
        print(f"skipped {len(tok_tests)} tokenizer tests (pass --tokenizer DIR)")
    print("ALL PASSED" if not bad else f"{bad} FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
