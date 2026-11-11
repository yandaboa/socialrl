"""Token-level asynchronous-messaging rollouts for RL (teams of n agents with random ids in 1..ID_MAX).

Same protocol as ../gen_async.py (send_message / check_inbox / wait_for_messages tools, inline push delivery at paragraph
boundaries via a "\\n\\n" stop string, token-count logical clock) but every agent's trajectory is kept as token ids so it can
be trained on directly: seq = prompt_ids | [generated ids (loss) | injected ids (no loss)]*.  Generated ids come back from
vLLM (`return_token_ids`), injected text (inbox blocks, tool results, turn markers) is tokenized locally.
"""
import asyncio, json, os, random, re, sys, time
import httpx
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gen_async import ASYNC_RULES, TOOLS, parse_tool_call, MIN_SEG, MAX_SEND, MAX_CHECK, MAX_WAIT, MAX_PUSH, WAIT_TOKENS, WALL_WAIT, CONTINUE
from gen_sync import SUFFIX, boxed

ID_MAX = 128
TEAM_RL = ("You are agent {i} of a team of {n} agents (agents {ids}). All {n} agents receive the same math problem and solve it in "
           "parallel. The team's score is highest when its agents reach correct solutions by DIFFERENT approaches, "
           "so the team wants to spread its bets across methods rather than have everyone try the same one.")
# chat-template pieces (Qwen3.5, thinking off) used to close an assistant turn around a tool result
TURN_TOOL = "<|im_end|>\n<|im_start|>user\n<tool_response>\n{res}\n</tool_response><|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
INLINE_INBOX = "<tool_response>\n{inbox}\n</tool_response>\n\n"
CLAIM_EXTRA = ("Before you start solving, call send_message once (to \"all\") saying which approach you will take, in at most 40 words. "
               "Then solve the problem; use the tools again only when it helps. ")
EXTRAS = {"free": "", "claim": CLAIM_EXTRA}


def parse_to_ids(s, ids, me):
    s = (s or "all").lower()
    if "all" in s or "every" in s or "team" in s:
        return None
    sel = {int(x) for x in re.findall(r"\d+", s) if int(x) in ids}
    sel.discard(me)
    return sel or None


def fmt_inbox(ms):
    return "Inbox (%d new message%s):\n" % (len(ms), "" if len(ms) == 1 else "s") + "\n".join(f"[agent {m['frm']} → {'you' if m['to'] else 'all'}]: {m['text']}" for m in ms)


class Team:
    def __init__(self, ids):
        self.ids, self.mail, self.seen = ids, [], {i: set() for i in ids}
        self.clock, self.done, self.waiting = {i: 0 for i in ids}, {i: False for i in ids}, {i: False for i in ids}
        self.cond = asyncio.Condition()

    def deliverable(self, i, upto):
        return [m for m in self.mail if m["id"] not in self.seen[i] and m["frm"] != i and (m["to"] is None or i in m["to"]) and m["t"] <= upto]

    def take(self, i, upto):
        ms = self.deliverable(i, upto)
        for m in ms:
            self.seen[i].add(m["id"])
        return ms

    async def notify(self):
        async with self.cond:
            self.cond.notify_all()

    async def post(self, i, to, text):
        self.mail.append({"id": len(self.mail), "frm": i, "to": to, "t": self.clock[i], "text": text})
        await self.notify()

    async def wait(self, i, c, k):
        self.waiting[i], t0 = True, time.time()
        try:
            async with self.cond:
                while True:
                    ms = self.take(i, c + k)
                    if ms:
                        return ms, max([c] + [m["t"] for m in ms])
                    others = [j for j in self.ids if j != i]
                    if all(self.done[j] or self.waiting[j] or self.clock[j] > c + k for j in others) or time.time() - t0 > WALL_WAIT:
                        return [], c + k
                    try:
                        await asyncio.wait_for(self.cond.wait(), 2.0)
                    except asyncio.TimeoutError:
                        pass
        finally:
            self.waiting[i] = False


class Rollout:
    def __init__(self, tok, urls, model, gen_tokens=4096, resp_max=6144, teams_inflight=16, seed=0):
        self.tok, self.model, self.gen_tokens, self.resp_max = tok, model, gen_tokens, resp_max
        self.clients = [httpx.AsyncClient(base_url=u, timeout=httpx.Timeout(3600, connect=60), limits=httpx.Limits(max_connections=1024, max_keepalive_connections=256)) for u in urls]
        self.sems = [asyncio.Semaphore(teams_inflight) for _ in urls]
        self.rng = random.Random(seed)
        self.enc_cache = {}

    def enc(self, s):
        if s not in self.enc_cache:
            self.enc_cache[s] = self.tok(s, add_special_tokens=False).input_ids
        return self.enc_cache[s]

    async def complete(self, cl, ids, max_tokens, seed, stop):
        body = {"model": self.model, "prompt": ids, "max_tokens": max_tokens, "temperature": 1.0, "top_p": 1.0, "top_k": -1, "seed": seed,
                "stop": stop, "include_stop_str_in_output": True, "return_token_ids": True}
        for attempt in range(4):
            try:
                r = await cl.post("/completions", json=body)
                r.raise_for_status()
                c = r.json()["choices"][0]
                return c["token_ids"], c["text"], c["finish_reason"], c.get("stop_reason")
            except Exception as e:
                err = e
                await asyncio.sleep(2 + 3 * attempt)
        raise RuntimeError(f"completion failed: {err!r}")

    async def run_agent(self, cl, team, ids, me, problem, seed, user_extra=""):
        n = len(ids)
        sysm = TEAM_RL.format(i=me, n=n, ids=", ".join(map(str, ids))) + ASYNC_RULES
        user = f"{problem}\n\n{user_extra}{SUFFIX}"
        prompt = self.tok.apply_chat_template([{"role": "system", "content": sysm}, {"role": "user", "content": user}], tokenize=False, add_generation_prompt=True, enable_thinking=False, tools=TOOLS)
        pids = self.enc(prompt)
        seq, mask = list(pids), [0] * len(pids)
        segs, transcript, events, cur = [], [], [], []

        def flush():
            if cur:
                transcript.append({"role": "assistant", "content": "\n\n".join(cur)}); cur.clear()
        clock = used = rounds = since_push = 0
        n_send = n_check = n_wait = n_push = n_bad = 0
        carry_ids, carry_txt = [], ""
        finish, err = "length", None
        while used < self.gen_tokens and len(seq) - len(pids) < self.resp_max and rounds < 600:
            rounds += 1
            max_new = min(self.gen_tokens - used, self.resp_max - (len(seq) - len(pids)))
            try:
                tids, text, fin, stop_reason = await self.complete(cl, seq, max_new, seed + 7919 * rounds, ["</tool_call>"] + ([] if carry_txt else ["\n\n"]))
            except Exception as e:
                finish, err = "error", repr(e)[:200]
                break
            k = len(tids)
            seq += tids; mask += [1] * k
            clock += k; used += k; since_push += k
            team.clock[me] = clock
            if stop_reason == "\n\n":
                if "<tool_call>" in carry_txt + text:  # inside a tool call: finish it before anything else
                    carry_txt += text
                    continue
                segs.append(text.rstrip()); cur.append(text.rstrip())
                if since_push >= MIN_SEG and n_push < MAX_PUSH and team.deliverable(me, clock):
                    ms = team.take(me, clock)
                    inj = INLINE_INBOX.format(inbox=fmt_inbox(ms))
                    seq += self.enc(inj); mask += [0] * len(self.enc(inj))
                    flush(); transcript.append({"role": "inbox", "content": fmt_inbox(ms)})
                    events.append({"type": "push", "t": clock, "n": len(ms), "from": [m["frm"] for m in ms]})
                    n_push += 1; since_push = 0
                continue
            await team.notify()
            if carry_txt:
                text, carry_txt = carry_txt + text, ""
            if "<tool_call>" in text and fin == "stop":
                j = text.index("<tool_call>")
                content, call = text[:j].rstrip(), text[j:]
                if content:
                    segs.append(content); cur.append(content)
                flush(); transcript.append({"role": "tool_call", "content": call})
                pc = parse_tool_call(call)
                if pc is None:
                    n_bad += 1
                    res = "The tool call could not be parsed. Continue your solution; use the exact tool-call format if you call a tool again."
                    events.append({"type": "bad_tool", "t": clock, "raw": call[:200]})
                else:
                    name, a = pc
                    if name == "send_message":
                        n_send += 1
                        msg = str(a.get("message", "")).strip()
                        to = parse_to_ids(str(a.get("to", "all")), set(ids), me)
                        if n_send > MAX_SEND or not msg:
                            res = "Message limit reached; finish your solution." if msg else "Empty message, nothing sent."
                        else:
                            await team.post(me, to, msg)
                            res = "Delivered to " + ("all teammates." if to is None else "agent(s) " + ",".join(map(str, sorted(to))) + ".")
                        events.append({"type": "send", "t": clock, "to": None if to is None else sorted(to), "text": msg})
                        ms = team.take(me, clock)
                        if ms:
                            res += "\n" + fmt_inbox(ms)
                            events.append({"type": "recv", "t": clock, "n": len(ms), "from": [m["frm"] for m in ms]})
                        res += CONTINUE
                    elif name == "check_inbox":
                        n_check += 1
                        ms = team.take(me, clock) if n_check <= MAX_CHECK else []
                        res = fmt_inbox(ms) if ms else ("(no new messages)" if n_check <= MAX_CHECK else "(inbox checks exhausted; continue solving)")
                        events.append({"type": "check", "t": clock, "n": len(ms), "from": [m["frm"] for m in ms]})
                    elif name == "wait_for_messages":
                        n_wait += 1
                        if n_wait > MAX_WAIT:
                            ms, res = [], "(wait limit reached; continue solving)"
                        else:
                            ms, clock = await team.wait(me, clock, WAIT_TOKENS)
                            team.clock[me] = clock
                            res = fmt_inbox(ms) if ms else "(no messages arrived; continue solving)"
                        events.append({"type": "wait", "t": clock, "n": len(ms), "from": [m["frm"] for m in ms]})
                        res += CONTINUE
                    else:
                        res = f"Unknown tool {name}. Available: send_message, check_inbox, wait_for_messages."
                        events.append({"type": "bad_tool", "t": clock, "raw": name})
                inj = TURN_TOOL.format(res=res)
                seq += self.enc(inj); mask += [0] * len(self.enc(inj))
                transcript.append({"role": "tool", "content": res})
                continue
            segs.append(text.rstrip()); cur.append(text.rstrip()); flush()
            finish = "stop" if fin == "stop" else "length"
            break
        flush()
        team.done[me] = True
        await team.notify()
        events.append({"type": "end", "t": clock, "finish": finish})
        sol = "\n\n".join(s for s in segs if s)
        return {"ids": seq, "mask": mask, "prompt_len": len(pids), "text": sol, "answer": boxed(sol), "finish": finish, "err": err, "gen_tokens": used,
                "agent_id": me, "events": events, "transcript": transcript, "n_send": n_send, "n_check": n_check, "n_wait": n_wait, "n_push": n_push, "n_bad": n_bad, "rounds": rounds,
                "n_recv": sum(e.get("n", 0) for e in events if e["type"] in ("push", "recv", "check", "wait"))}

    async def run_team(self, k, problem, n, seed, user_extra=""):
        s = k % len(self.clients)
        async with self.sems[s]:
            ids = sorted(self.rng.sample(range(1, ID_MAX + 1), n))
            team = Team(ids)
            res = await asyncio.gather(*(self.run_agent(self.clients[s], team, ids, me, problem, seed + 13 * j, user_extra) for j, me in enumerate(ids)))
            return res

    async def run_batch(self, problems, n=8, seed=0, user_extra="", progress=None):
        """problems: list of problem strings (one team each; repeat a problem for several teams). -> list of lists of agent dicts"""
        t0 = time.time()
        out = await asyncio.gather(*(self.run_team(k, p, n, seed + 100003 * k, user_extra) for k, p in enumerate(problems)))
        if progress:
            progress(f"rollout {len(problems)} teams x {n} in {time.time() - t0:.0f}s")
        return out

    async def reload_weights(self, path):
        for cl in self.clients:
            root = str(cl.base_url).rstrip("/")
            root = root[:-3] if root.endswith("/v1") else root   # dev endpoints live at the server root, not under /v1
            r = await cl.post(root + "/collective_rpc", json={"method": "load_weights_from", "args": [path]}, timeout=600)
            r.raise_for_status()
            await cl.post(root + "/reset_prefix_cache", timeout=120)
