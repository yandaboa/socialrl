"""Episode engine for decentralized exploration: the environment side (`World`), token-exact private histories (`History`),
the seeded discrete-event runner for scripted explorers (`run_scripted`) and the concurrent runner for a served model
(`run_model`). Both runners go through the same World, Mailbox and History code.

Rules implemented (paper Appendix F):
  * each explorer acts on its own private position; the first legal move into the exit ends the episode for everyone;
  * a complete tool call runs at once and its result is appended to the caller's history as a tool output;
  * a message is recorded on arrival; the recipient learns of it at its next request boundary, as one more tool output holding
    unread counts by sender (never the text). An idle recipient is woken by the arrival;
  * an explorer that ends a response without a tool call is idle and spends nothing until a message arrives;
  * generation is requested in pieces of at most `chunk` tokens; a response continues across pieces from the exact sampled
    prefix (no new assistant turn), unless a notification is pending, in which case the prefix is kept, the notification is
    appended as a tool output and the explorer continues in a new turn;
  * termination: success | quiescence (everyone idle or finished) | infrastructure failure. There is no move cap and no
    final-answer phase.

A history is the model's exact token sequence. mask[i] = 1 marks tokens the explorer itself produced (reasoning, tool calls,
and the closing <|im_end|> of each of its turns); everything else (system prompt, tool schemas, observations, notifications,
inbox contents, chat headers) is 0."""
import asyncio
import json
import random
import time

import mailbox as mb
import tree_env as te
from expert import Expert, assistant_text
from prompts import FIRST_USER, system_prompt, tool_names, tools_for

ALLOWANCE, CONTEXT, CHUNK = 8192, 32768, 1024


def team_names(ep_seed, n):
    """Names drawn from agent_1..agent_64 without replacement; each agent sees its teammates in its own shuffled order."""
    r = random.Random(f"{ep_seed}|names")
    names = [f"agent_{i}" for i in r.sample(range(1, 65), n)]
    mates = {}
    for a in names:
        o = [x for x in names if x != a]; r.shuffle(o); mates[a] = o
    return names, mates


class World:
    """Environment service: the tree, every explorer's position, the mailbox, and the authoritative event log."""

    def __init__(self, tree, names, comm=True, drop=False):
        self.tree, self.names, self.comm, self.math = tree, list(names), comm, bool(tree.gates)
        self.pos = {n: te.Position(tree) for n in names}
        self.box = mb.Mailbox(names, drop=drop) if comm else None
        self.t, self.winner, self.log, self.exited = 0, None, [], {}

    def first_obs(self, name):
        return te.render(te.observe(self.tree, self.pos[name]))

    def execute(self, name, call):
        """Run one tool call. Returns (tool output text, names the call delivered a message to)."""
        self.t += 1
        ev = {"t": self.t, "agent": name, "room": self.pos[name].room, "tool": call[0] if call else None, "args": call[1] if call else None, "ok": True}
        delivered, tool, args = [], (call[0] if call else None), (call[1] if call else {})
        if call is None or tool not in tool_names(self.comm, self.math):
            out = {"error": "Invalid tool call. Call one tool as a JSON object inside <tool_call></tool_call>; available tools: " + ", ".join(tool_names(self.comm, self.math)) + "."}
            ev["ok"] = False
        elif tool == "move":
            out, ok = te.move(self.tree, self.pos[name], args.get("room", ""))
            ev["ok"], ev["to_room"] = ok, self.pos[name].room
            if self.pos[name].at_exit:
                self.exited.setdefault(name, self.pos[name].room); ev["exit"] = True
                if self.winner is None:
                    self.winner = name
        elif tool == "look":
            out = te.observe(self.tree, self.pos[name])
        elif tool == "submit_answer":
            out, ev["ok"] = te.submit(self.tree, self.pos[name], args.get("answer", ""))
            ev["result"] = out.get("result")
        elif tool == "message":
            if "text" not in args or "to" not in args:
                out, ev["ok"] = {"error": "message needs \"to\" and \"text\"."}, False
            else:
                out, delivered = self.box.send(name, args["to"], str(args["text"])[:2000], self.t)
                ev["ok"] = "error" not in out
        elif tool == "read_messages":
            out, ids = self.box.read(name, self.t); ev["read_ids"] = ids
        else:
            out = self.box.check(name, self.t)
        self.log.append(ev)
        return json.dumps(out), delivered

    def due(self, name):
        return self.comm and self.box.due(name)

    def notify(self, name):
        return json.dumps(self.box.notify(name, self.t))


class History:
    """Token-exact private history of one explorer, built piecewise so that every continuation request reuses the exact prefix."""

    def __init__(self, tok, system, first_user, tools):
        ids = tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": first_user}], tools=tools, add_generation_prompt=True, tokenize=True, enable_thinking=True)
        ids = list(ids["input_ids"] if hasattr(ids, "keys") else ids)
        self.tok, self.ids, self.mask, self.prompt_len = tok, ids, [0] * len(ids), len(ids)
        self.lp = [0.0] * len(ids)                 # sampler log-probability of every generated token (0 elsewhere)
        self.im_end = tok.convert_tokens_to_ids("<|im_end|>")
        self.events = [{"role": "system", "content": system}, {"role": "user", "content": first_user}]

    def generated(self, ids, lps=None):
        self.ids += ids; self.mask += [1] * len(ids)
        self.lp += (list(lps) + [0.0] * len(ids))[:len(ids)] if lps else [0.0] * len(ids)
        if self.events[-1]["role"] == "assistant" and self.events[-1].get("open"):
            self.events[-1]["n_tok"] += len(ids)
        else:
            self.events.append({"role": "assistant", "open": True, "n_tok": len(ids), "start": len(self.ids) - len(ids)})

    def end_turn(self, own=True, lp=0.0):
        """Close the assistant turn. own=True: the explorer ended it itself (counted as its token); False: the harness cut it."""
        self.ids.append(self.im_end); self.mask.append(1 if own else 0); self.lp.append(lp if own else 0.0)
        e = self.events[-1]
        e["text"] = self.tok.decode(self.ids[e["start"]:len(self.ids) - 1], skip_special_tokens=False); e.pop("open", None); e["closed_by"] = "agent" if own else "harness"

    def tool(self, outputs, reopen=True):
        s = "\n<|im_start|>user" + "".join(f"\n<tool_response>\n{o}\n</tool_response>" for o in outputs) + "<|im_end|>\n" + ("<|im_start|>assistant\n" if reopen else "")
        e = self.tok.encode(s, add_special_tokens=False)
        self.ids += e; self.mask += [0] * len(e); self.lp += [0.0] * len(e)
        self.events.append({"role": "tool", "outputs": list(outputs)})

    @property
    def supervised(self):
        return sum(self.mask)


def render_events(tok, events, comm, math=False):
    """Rebuild (ids, mask) from a stored private event list (system, user, then assistant / tool events)."""
    h = History(tok, events[0]["content"], events[1]["content"], tools_for(comm, math))
    for i, e in enumerate(events[2:], 2):
        if e["role"] == "assistant":
            k = len(h.ids)
            h.generated(tok.encode(e["text"], add_special_tokens=False)); h.end_turn(own=e.get("closed_by", "agent") == "agent")
            if e.get("supervise") is False:           # a demonstrated response that must not be imitated (a deliberately wrong answer)
                h.mask[k:] = [0] * (len(h.ids) - k)
        else:
            h.tool(e["outputs"], reopen=i < len(events) - 1)
    return h.ids, h.mask


def parse_call(text):
    """(name, args) of the tool call a response ends with, or None. The JSON object must sit inside <tool_call></tool_call>."""
    i = text.rfind("<tool_call>")
    if i < 0:
        return None
    try:
        j, _ = json.JSONDecoder().raw_decode(text[i + len("<tool_call>"):].lstrip())
        name, args = j.get("name"), j.get("arguments") or {}
        if isinstance(args, str):
            args = json.loads(args)
        return (str(name), args) if name and isinstance(args, dict) else None
    except Exception:
        return None


def _record(tree, names, mates, world, private, agents, comm, reason, ep_seed, extra=None):
    return {"env": te.ENV_VERSION, "ep_seed": str(ep_seed), "tree_seed": tree.seed, "map_hash": tree.map_hash, "depth": tree.d, "comm": comm, "math": bool(tree.gates), "names": names, "mates": mates,
            "success": world.winner is not None, "winner": world.winner, "exited": dict(world.exited), "exits": len(tree.exits), "termination": reason, "agents": agents, "private": private, "log": world.log,
            "mail": world.box.events if world.box else [], **(extra or {})}


# ------------------------------------------------------------------ scripted explorers (demonstrations)
def run_scripted(tree, ep_seed, n_agents=4, comm=True, tie_break="random", drop=False, policies=None, max_events=200000, p_wrong=0.0):
    """Discrete-event run: at every step one runnable explorer, chosen by a seeded RNG, produces one response (reasoning + at
    most one tool call) and receives its result. `policies` (name -> object with feed/act) replaces the experts in tests.
    Returns the raw episode record; private[name] is the explorer's event list (text), without token ids."""
    names, mates = team_names(ep_seed, n_agents)
    world = World(tree, names, comm=comm, drop=drop)
    pol = policies(names) if policies else {n: Expert(n, f"{ep_seed}|{k}", comm=comm, tie_break=tie_break, p_wrong=p_wrong) for k, n in enumerate(names)}
    sched = random.Random(f"{ep_seed}|sched")
    private, idle, runnable = {}, set(), list(names)
    for n in names:
        o = world.first_obs(n)
        private[n] = [{"role": "system", "content": system_prompt(n, mates[n], comm, math=world.math)}, {"role": "user", "content": FIRST_USER.format(obs=o)}]
        pol[n].feed([o])

    def give(n, outs):
        private[n].append({"role": "tool", "outputs": outs}); pol[n].feed(outs)

    reason = "infra_failure"
    for _ in range(max_events):
        if not runnable:
            reason = "quiescence"; break
        n = sched.choice(runnable)
        reasoning, call = pol[n].act()
        private[n].append({"role": "assistant", "text": assistant_text(reasoning, call), "reasoning": reasoning, "call": list(call) if call else None, **({"supervise": False} if getattr(pol[n], "unsupervised", False) else {})})
        if call is None:                                # ended the response without a tool call: idle until a message arrives
            runnable.remove(n); idle.add(n)
            if world.due(n):
                idle.discard(n); runnable.append(n); give(n, [world.notify(n)])
            continue
        out, delivered = world.execute(n, call)
        if world.winner is not None:
            private[n].append({"role": "tool", "outputs": [out]}); reason = "success"; break
        give(n, [out] + ([world.notify(n)] if world.due(n) else []))
        for r in delivered:                             # an idle recipient is woken by the arrival
            if r in idle:
                idle.discard(r); runnable.append(r); give(r, [world.notify(r)])
    agents = {n: {"moves": world.pos[n].moves, "visited": world.pos[n].visited, "state": "idle" if n in idle else "active", "solved": world.pos[n].solved, "wrong": world.pos[n].wrong} for n in names}
    return _record(tree, names, mates, world, private, agents, comm, reason, ep_seed, {"policy": "scripted", "tie_break": tie_break})


def run_scripted_solo(tree, ep_seed, n_agents=4, tie_break="random", p_wrong=0.0):
    """Solo demonstrations: the same tree, names and explorer seeds as the team episode, but every explorer searches alone
    (no messages, its own episode) until it reaches the exit itself. Returns one record per explorer."""
    names, _ = team_names(ep_seed, n_agents)
    out = []
    for k, n in enumerate(names):
        world, ex = World(tree, [n], comm=False), Expert(n, f"{ep_seed}|{k}", comm=False, tie_break=tie_break, p_wrong=p_wrong)
        o = world.first_obs(n)
        priv = [{"role": "system", "content": system_prompt(n, [], False, math=world.math)}, {"role": "user", "content": FIRST_USER.format(obs=o)}]
        ex.feed([o]); reason = "infra_failure"
        for _ in range(100000):
            reasoning, call = ex.act()
            priv.append({"role": "assistant", "text": assistant_text(reasoning, call), "reasoning": reasoning, "call": list(call) if call else None, **({"supervise": False} if ex.unsupervised else {})})
            if call is None:
                reason = "quiescence"; break
            res, _ = world.execute(n, call)
            priv.append({"role": "tool", "outputs": [res]})
            if world.winner:
                reason = "success"; break
            ex.feed([res])
        agents = {n: {"moves": world.pos[n].moves, "visited": world.pos[n].visited, "state": "active"}}
        out.append(_record(tree, [n], {n: []}, world, {n: priv}, agents, False, reason, ep_seed, {"policy": "scripted", "tie_break": tie_break, "solo_index": k}))
    return out


# ------------------------------------------------------------------ served model
async def run_model(tok, gen, tree, ep_seed, n_agents=4, comm=True, drop=False, allowance=ALLOWANCE, context=CONTEXT, chunk=CHUNK, keep_ids=False, finish_all=False, resp_cap=None):
    """Concurrent run of a served policy. `gen(prompt_ids, max_tokens, seed)` -> (token_ids, stop_reason) where stop_reason is
    "tool" (the piece ends with </tool_call>), "eos" (the model ended its response) or "length". Every explorer has its own seed
    stream (ep_seed, explorer index, request index), so sampling does not depend on the order in which requests complete.
    gen may return a third item, the log-probabilities of the tokens (kept for RL in rec["lps"] when keep_ids is set).
    finish_all=True (RL training on trees with several exits): the first exit does not end the episode; an explorer that reaches
    an exit is done and the others go on until they exit, idle or run out of allowance. resp_cap bounds the tokens after the
    first prompt (generated + tool outputs) so that a history fits the trainer's response length."""
    names, mates = team_names(ep_seed, n_agents)
    world = World(tree, names, comm=comm, drop=drop)
    H = {n: History(tok, system_prompt(n, mates[n], comm, allowance, context, math=world.math), FIRST_USER.format(obs=world.first_obs(n)), tools_for(comm, world.math)) for n in names}
    st = {n: {"state": "active", "used": 0, "requests": 0, "invalid": 0, "calls": 0, "interrupts": 0, "gen_s": 0.0, "wake": None} for n in names}
    over, t0 = asyncio.Event(), time.time()
    info = {"reason": None, "error": None}

    def settle():                                         # everyone idle or finished and nothing can wake anyone
        if (finish_all or world.winner is None) and all(s["state"] != "active" for s in st.values()):
            info["reason"] = info["reason"] or ("success" if world.winner is not None else "quiescence"); over.set()

    def deliver(to):
        for r in to:
            if st[r]["state"] == "idle":
                st[r]["state"] = "active"; st[r]["wake"].set()

    async def agent(k, n):
        h, s = H[n], st[n]
        rs = random.Random(f"{ep_seed}|gen|{k}")
        while not over.is_set():
            kind = None
            while True:                                   # one response, possibly over several requests
                mt = min(chunk, allowance - s["used"], context - len(h.ids) - 2)
                if resp_cap is not None:                  # leave room for the tool output that follows the response
                    mt = min(mt, h.prompt_len + resp_cap - len(h.ids) - 700)
                if mt <= 0:
                    kind = "budget" if allowance - s["used"] <= 0 else "context"; break
                t1 = time.time()
                res = await gen(h.ids, mt, rs.getrandbits(31))
                if over.is_set():
                    return                                # tokens produced after the authoritative end are not recorded
                ids, stop, lps = list(res[0]), res[1], (list(res[2]) if len(res) > 2 and res[2] is not None else None)
                s["requests"] += 1; s["gen_s"] += time.time() - t1; s["used"] += len(ids)
                eos_lp = 0.0
                if ids and ids[-1] == h.im_end:
                    eos_lp = lps[len(ids) - 1] if lps and len(lps) >= len(ids) else 0.0
                    ids, stop = ids[:-1], "eos"
                h.generated(ids, lps[:len(ids)] if lps else None)
                if stop in ("tool", "eos"):
                    kind = stop; break
                if s["used"] >= allowance:
                    kind = "budget"; break
                if world.due(n):
                    kind = "interrupt"; break
            if kind == "tool":
                h.end_turn(own=False)                     # the request stopped at </tool_call>; the harness closes the turn
                e = h.events[-1]
                call = parse_call(e["text"])
                s["calls"] += 1; s["invalid"] += call is None
                out, delivered = world.execute(n, call)
                e["call"] = list(call) if call else None
                s["invalid"] += (call is not None and not world.log[-1]["ok"])
                if finish_all and n in world.exited:
                    h.tool([out], reopen=False); s["state"] = "exited"; deliver(delivered); settle(); return
                if not finish_all and world.winner is not None:
                    h.tool([out], reopen=False); info["reason"] = "success"; over.set(); return
                h.tool([out] + ([world.notify(n)] if world.due(n) else []))
                deliver(delivered)
            elif kind == "eos":                           # ended the response without a tool call: idle
                h.end_turn(own=True, lp=eos_lp)
                if world.due(n):
                    h.tool([world.notify(n)]); continue
                if not comm:
                    s["state"] = "finished_idle"; settle(); return
                s["state"], s["wake"] = "idle", asyncio.Event()
                settle()
                await s["wake"].wait()
                if over.is_set():
                    return
                h.tool([world.notify(n)])
            elif kind == "interrupt":                     # a piece ended mid-response with a notification pending
                s["interrupts"] += 1
                h.end_turn(own=False); h.tool([world.notify(n)])
            else:                                         # allowance spent or context full
                if h.events[-1].get("open"):
                    h.end_turn(own=False)
                s["state"] = "finished_" + kind; settle(); return

    tasks = [asyncio.ensure_future(agent(k, n)) for k, n in enumerate(names)]
    waiter = asyncio.ensure_future(over.wait())
    pending = set(tasks) | {waiter}
    while True:                                           # stop at the authoritative end, at the first failed request, or when all explorers are done
        done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
        bad = [t for t in done if t is not waiter and not t.cancelled() and t.exception() is not None]
        if bad:
            info["reason"], info["error"] = "infra_failure", repr(bad[0].exception())
        if bad or waiter in done or pending <= {waiter}:
            break
    over.set()
    for s in st.values():
        if s["wake"] is not None:
            s["wake"].set()
    for t in tasks + [waiter]:
        t.cancel()
    await asyncio.gather(*tasks, waiter, return_exceptions=True)
    for h in H.values():
        if h.events[-1].get("open"):
            h.end_turn(own=False)
    agents = {n: {"moves": world.pos[n].moves, "visited": world.pos[n].visited, "state": st[n]["state"], "gen_tokens": st[n]["used"], "requests": st[n]["requests"],
                  "tool_calls": st[n]["calls"], "invalid": st[n]["invalid"], "interrupts": st[n]["interrupts"], "gen_s": round(st[n]["gen_s"], 2), "history_tokens": len(H[n].ids),
                  "solved": world.pos[n].solved, "wrong": world.pos[n].wrong, "sealed": len(world.pos[n].sealed)} for n in names}
    private = {n: [{k: v for k, v in e.items() if k != "start"} for e in H[n].events] for n in names}
    rec = _record(tree, names, mates, world, private, agents, comm, info["reason"] or "quiescence", ep_seed, {"policy": "model", "drop": drop, "wall_s": round(time.time() - t0, 2), "error": info["error"]})
    if keep_ids:
        rec["ids"], rec["mask"], rec["lps"], rec["prompt_len"] = {n: H[n].ids for n in names}, {n: H[n].mask for n in names}, {n: H[n].lp for n in names}, {n: H[n].prompt_len for n in names}
    return rec
