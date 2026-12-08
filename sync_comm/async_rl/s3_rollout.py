"""Token-level rollouts under the s^3 harness (gen_s3.py), for RL on the s3_coord_min arm.

Same mechanics as the eval client: tools message(to, text) / read_messages() / check_notifications(); generation in pieces of
at most 1024 tokens; unread-count notifications appended as a tool output at the next piece boundary or with the next tool
result; an agent that ends a response without a tool call or a boxed answer goes idle and is woken by a new message; when the
team is quiet, every agent without an answer gets one final-answer request with a reserved allowance.
System prompt = task rules + "Coordinate approaches with your teammates; ..." + own name + allowance + notification/idleness
rules.  No teammate list; names are drawn per team from agent_1..agent_128.
Every trajectory is kept as token ids: seq = prompt | [generated ids (loss) | injected ids (no loss)]* ; the injected text
(tool results, notifications, turn markers, the final-answer request) is tokenized locally.
Agent dicts carry the keys rl_train.py expects (n_send = messages, n_recv = read_messages calls, n_push = notifications,
n_wait = idle episodes).
"""
import asyncio, json, os, random, sys, time
import httpx
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gen_s3 import Board, notice, parse_to, TASK, COORD_MIN, NOCOMM, NOTIF_RULES, IDLE_RULES, TOOLS, FINAL_USER, WHO_TEAM, COORD_TEAM, OPEN_RULE, GOAL_TAIL
from gen_async import parse_tool_call
from gen_sync import SUFFIX, boxed

NAME_POOL = [f"agent_{i}" for i in range(1, 129)]
TOOL_TURN = "<|im_end|>\n<|im_start|>user\n<tool_response>\n{res}\n</tool_response><|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
TOOL_AFTER_EOS = "\n<|im_start|>user\n<tool_response>\n{res}\n</tool_response><|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
FINAL_TURN = "<|im_end|>\n<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
FINAL_AFTER_EOS = "\n<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
EXTRAS = {"coord_min": ""}


TEAM_PROMPTS = {"who": WHO_TEAM, "coord": COORD_TEAM}     # S3_PROMPT: team-strategy prompts of the merged protocol (gen_s3.py s3o_who / s3o_coord)


def system_prompt(me, allowance, maxlen, no_comm=False, prompt="coord_min", n=4):
    if prompt.startswith("m_"):                  # math claim / report protocol (s3_math/protocol.py): m_plain, m_teacher_<version>
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "s3_math"))
        from protocol import system_prompt_math
        return system_prompt_math(prompt, me, allowance, maxlen, no_comm)
    if prompt in TEAM_PROMPTS and not no_comm:   # identical to the eval client's s3o_* system prompt
        return (" ".join((TEAM_PROMPTS[prompt], OPEN_RULE, GOAL_TAIL)).replace("{n}", str(n))
                + f"\n\nYou are {me}. Your generation allowance is {allowance} tokens; your context window is {maxlen} tokens, including observations."
                + "\n\n" + NOTIF_RULES + " " + IDLE_RULES)
    if no_comm:   # same wording as the eval's s3_nocomm arm (gen_s3.py): no tools, no notification / idleness rules
        return (NOCOMM + "\n\n" + TASK[: TASK.index(" If you end a response")]
                + f"\n\nYou are {me}. Your generation allowance is {allowance} tokens; your context window is {maxlen} tokens, including observations.")
    return (TASK + " " + COORD_MIN + f"\n\nYou are {me}. Your generation allowance is {allowance} tokens; your context window is {maxlen} tokens, including observations."
            + "\n\n" + NOTIF_RULES + " " + IDLE_RULES)


class S3Rollout:
    def __init__(self, tok, urls, model, gen_tokens=6144, resp_max=12288, teams_inflight=16, seed=0, piece=1024, final_tokens=1024, maxlen=16384):
        self.tok, self.model, self.allowance, self.resp_max = tok, model, gen_tokens, resp_max
        self.piece, self.final_tokens, self.maxlen = piece, final_tokens, maxlen
        self.clients = [httpx.AsyncClient(base_url=u, timeout=httpx.Timeout(3600, connect=60), limits=httpx.Limits(max_connections=1024, max_keepalive_connections=256)) for u in urls]
        self.sems = [asyncio.Semaphore(teams_inflight) for _ in urls]
        self.rng = random.Random(seed)
        self.eos = tok.convert_tokens_to_ids("<|im_end|>")
        self.enc_cache = {}

    def enc(self, s):
        if s not in self.enc_cache:
            if len(self.enc_cache) > 20000:
                self.enc_cache.clear()
            self.enc_cache[s] = self.tok(s, add_special_tokens=False).input_ids
        return self.enc_cache[s]

    async def complete(self, cl, ids, max_tokens, seed, stop):
        body = {"model": self.model, "prompt": ids, "max_tokens": max_tokens, "temperature": 1.0, "top_p": 1.0, "top_k": -1, "seed": seed,
                "stop": stop, "include_stop_str_in_output": True, "return_token_ids": True, **getattr(self, "extra_body", {})}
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

    stream_pieces = os.environ.get("S3_STREAM", "1") == "1"
    # S3_NO_COMM=1: control arm without communication. No tools in the prompt; each agent works alone until it answers,
    # spends its allowance or ends its response, then gets the usual final-answer request.  Everything else is unchanged.
    no_comm = os.environ.get("S3_NO_COMM", "0") == "1"
    # Merged protocol (S3_OPENING=1): every agent's first step is one message to all with its plan (at most S3_OPEN_TOKENS); when all
    # teammates have posted or declined, each sees the others' plans with its delivery result; then free-form messaging as before.
    opening = os.environ.get("S3_OPENING", "0") == "1"
    open_tokens = int(os.environ.get("S3_OPEN_TOKENS", "384"))
    prompt_name = os.environ.get("S3_PROMPT", "coord_min")

    async def stream_target(self, cl):
        """(httpx client, url, model, release callback) for a streamed completion; cl is an httpx client here."""
        return cl, "/completions", self.model, None

    stall_s = 0.0       # > 0: a stream that delivers nothing for this long is treated as aborted (async trainers pause servers)
    max_resumes = 200

    async def before_stream(self, cl):
        """Hook run before every (re)submission of a streamed request: admission gate / policy-version probe."""
        return

    def _trim_partial_stop(self, tids, lps, stop):
        """Drop trailing tokens that end in a proper prefix of a stop string: the server matches stop strings only inside
        one request, so a stop string split across an abort/resume boundary would otherwise be missed."""
        for _ in range(8):
            if not tids or not stop:
                break
            tail = self.tok.decode(tids[-8:], skip_special_tokens=True)
            if not any(tail.endswith(s[:k]) for s in stop for k in range(1, len(s))):
                break
            tids.pop()
            if lps:
                lps.pop()

    async def complete_stream(self, cl, ids, max_tokens, seed, stop, cut):
        """One streamed request that covers several 1024-token pieces.  At every piece boundary (multiples of self.piece
        tokens from the start of this request) `cut(text_so_far)` is asked whether the piece should end there (a
        notification is pending); if so the stream is closed (vLLM aborts the request), the tokens are truncated to the
        boundary and the call returns finish 'length', exactly what the one-request-per-piece loop would have produced.
        Otherwise generation simply continues, so the context is never resubmitted at a no-op boundary (resubmission
        re-prefills everything generated since the last prefill: vLLM caches hybrid GDN state only at prefill).

        Partial rollouts (async trainers): when the server aborts the request (weight update, engine pause) or the stream
        stalls or closes without a finish reason, the tokens received so far are kept and the request is resubmitted as
        prompt + those tokens with the remaining budget, after `before_stream` (which waits for the server to accept
        work again).  The caller sees one completion; the tokens after the resume come from the newer policy."""
        body = {"temperature": 1.0, "top_p": 1.0, "top_k": -1, "stop": stop, "include_stop_str_in_output": True, "stream": True,
                "return_token_ids": True, "logprobs": 0, **getattr(self, "extra_body", {})}
        ids, max_tokens = list(ids), int(max_tokens)
        tids, lps, fin, stop_reason, cut_at, nb = [], [], None, None, None, self.piece
        err, fails, resumes = None, 0, 0
        while fin is None and not cut_at:
            if len(tids) >= max_tokens:
                fin = "length"
                break
            if fails >= 4 or resumes > self.max_resumes:
                raise RuntimeError(f"streamed completion failed: {err!r} (resumes={resumes})")
            await self.before_stream(cl)
            client, url, model, release = await self.stream_target(cl)
            body.update(model=model, prompt=ids + tids, max_tokens=max_tokens - len(tids), seed=(int(seed) + 104729 * resumes) % (2**31))
            got, aborted = len(tids), False
            try:
                async with client.stream("POST", url, json=body) as r:
                    r.raise_for_status()
                    it = r.aiter_lines().__aiter__()
                    while True:
                        try:
                            if self.stall_s > 0 and len(tids) == got:
                                line = await asyncio.wait_for(it.__anext__(), self.stall_s)
                            else:
                                line = await it.__anext__()
                        except (StopAsyncIteration, asyncio.TimeoutError):
                            aborted = True
                            break
                        if not line.startswith("data: "):
                            continue
                        if line[6:].strip() == "[DONE]":
                            aborted = True      # no finish reason was sent
                            break
                        c = json.loads(line[6:])["choices"][0]
                        tids += c.get("token_ids") or []
                        lps += [x if x is not None else 0.0 for x in ((c.get("logprobs") or {}).get("token_logprobs") or [])]
                        if c.get("finish_reason"):
                            if c["finish_reason"] == "abort":
                                aborted = True
                            else:
                                fin, stop_reason = c["finish_reason"], c.get("stop_reason")
                            break
                        while len(tids) >= nb:
                            if cut(self.tok.decode(tids[:nb], skip_special_tokens=True)):
                                cut_at = nb
                                break
                            nb += self.piece
                        if cut_at:
                            break
            except Exception as e:
                err, aborted = e, False
                fails += 1
                del tids[got:], lps[got:]      # a failed attempt contributes nothing
                await asyncio.sleep(2 + 3 * fails)
            finally:
                if release:
                    release()
            if aborted and fin is None and not cut_at:
                resumes += 1
                self.n_resumed = getattr(self, "n_resumed", 0) + 1
                if len(lps) != len(tids):
                    lps = lps[:len(tids)] + [0.0] * (len(tids) - len(lps))
                self._trim_partial_stop(tids, lps, stop)
                await asyncio.sleep(1.0)
        if cut_at:
            tids, lps, fin, stop_reason = tids[:cut_at], lps[:cut_at], "length", None
        self.record_logprobs(cl, tids, lps)
        return tids, self.tok.decode(tids, skip_special_tokens=True), fin, stop_reason

    def record_logprobs(self, cl, tids, lps):
        pass

    async def run_agent(self, cl, board, names, me, problem, seed):
        prompt = self.tok.apply_chat_template([{"role": "system", "content": system_prompt(me, self.allowance, self.maxlen, self.no_comm, self.prompt_name, len(names))}, {"role": "user", "content": f"{problem}\n\n{SUFFIX}"}],
                                              tokenize=False, add_generation_prompt=True, enable_thinking=False, **({} if self.no_comm else {"tools": TOOLS}))
        stops = [] if self.no_comm else ["</tool_call>"]
        pids = self.enc(prompt)
        st = {"seq": list(pids), "mask": [0] * len(pids), "prompt_len": len(pids), "segs": [], "transcript": [], "events": [], "used": 0, "pieces": 0,
              "after_eos": False, "answer": None, "finish": "spent", "err": None, "agent_id": me,
              "n_send": 0, "n_recv": 0, "n_check": 0, "n_push": 0, "n_wait": 0, "n_wake": 0, "n_bad": 0}
        work_limit = len(pids) + self.resp_max - self.final_tokens - 256      # leave room for the final-answer turn
        turn = ""                                                              # text generated since the last injection

        def inject(s):
            ids = self.enc(s)
            st["seq"] += ids; st["mask"] += [0] * len(ids)

        def flush(text):
            if text.strip():
                st["segs"].append(text.strip()); st["transcript"].append({"role": "assistant", "content": text.strip()})

        first = self.opening and not self.no_comm
        while st["used"] < self.allowance and len(st["seq"]) < work_limit:
            st["pieces"] += 1
            was_first, first = first, False
            try:
                if self.stream_pieces:
                    max_new = min(self.allowance - st["used"], work_limit - len(st["seq"]), self.open_tokens if was_first else 10**9)

                    def cut(t, turn=turn):   # end the piece here iff a notification is pending and no tool call is open
                        full = turn + t
                        return board.pending(me) and full.rfind("<tool_call>") <= full.rfind("</tool_call>")
                    tids, text, fin, stop_reason = await self.complete_stream(cl, st["seq"], max_new, seed + 7919 * st["pieces"], stops, (lambda t: False) if was_first else cut)
                else:
                    max_new = min(self.open_tokens if was_first else self.piece, self.allowance - st["used"], work_limit - len(st["seq"]))
                    tids, text, fin, stop_reason = await self.complete(cl, st["seq"], max_new, seed + 7919 * st["pieces"], stops)
            except Exception as e:
                board.open_register(me)
                st["finish"], st["err"] = "error", str(e)[:200]
                break
            st["seq"] += tids; st["mask"] += [1] * len(tids); st["used"] += len(tids); st["after_eos"] = False
            turn += text
            is_call = not self.no_comm and stop_reason == "</tool_call>" and "<tool_call>" in turn
            if was_first and not is_call:          # no opening message: do not hold the team up; the plans arrive as a notification
                board.open_register(me); st["events"].append({"type": "no_opening", "t": st["used"]})
            if is_call:
                k = turn.rfind("<tool_call>")
                flush(turn[:k]); call = turn[k:]; turn = ""
                st["transcript"].append({"role": "tool_call", "content": call})
                pc = parse_tool_call(call); name = pc[0] if pc else None
                if was_first and name != "message":
                    board.open_register(me)
                    if pc is not None:
                        await board.open_wait()     # e.g. read_messages first: it then returns the teammates' plans
                if pc is None:
                    st["n_bad"] += 1; res = "Unknown tool."
                    st["events"].append({"type": "bad_tool", "t": st["used"]})
                elif name == "message":
                    a = pc[1]; to = parse_to(a.get("to"), names, me); txt = str(a.get("text", "")).strip()
                    if to == "bad" or not txt:
                        if was_first:
                            board.open_register(me)
                        st["n_bad"] += 1
                        res = "Delivery failed: unknown recipient; use a teammate's name or all." if to == "bad" else "Delivery failed: empty text."
                    else:
                        rc = board.send(me, to, txt, st["used"]); st["n_send"] += 1
                        res = f"Delivered to {'all teammates' if to is None else to} ({len(rc)} recipient{'s' if len(rc) != 1 else ''}). Sending does not read incoming messages."
                        st["events"].append({"type": "send", "t": st["used"], "to": "all" if to is None else to, "text": txt, **({"opening": True} if was_first else {})})
                        if was_first:               # opening barrier: wait for everyone's plan, then show them with this result
                            board.open_register(me); await board.open_wait()
                            ms = board.read(me)
                            res += "\nOpening messages from your teammates:\n" + ("\n".join(f"[{m['from']}]: {m['text']}" for m in ms) if ms else "(none of your teammates sent an opening message)")
                            st["events"].append({"type": "opening_read", "t": st["used"], "n": len(ms), "from": [m["from"] for m in ms]})
                elif name == "read_messages":
                    ms = board.read(me); st["n_recv"] += 1
                    res = "\n".join(f"[{m['from']}]: {m['text']}" for m in ms) if ms else "(no unread messages)"
                    st["events"].append({"type": "read", "t": st["used"], "n": len(ms), "from": [m["from"] for m in ms]})
                elif name == "check_notifications":
                    st["n_check"] += 1; c = board.counts(me); board.last_notified[me] = dict(c)
                    res = json.dumps({"unread_by_sender": c}) if c else json.dumps({"unread_by_sender": {}, "notice": "No unread messages."})
                else:
                    st["n_bad"] += 1; res = f"Unknown tool {name}."
                if board.pending(me) and name != "read_messages":
                    c = board.counts(me); res += "\n" + notice(c); board.last_notified[me] = dict(c); st["n_push"] += 1
                inject(TOOL_TURN.format(res=res)); st["transcript"].append({"role": "tool", "content": res})
                continue
            if fin == "length":
                if st["used"] >= self.allowance or len(st["seq"]) >= work_limit:
                    break
                if self.no_comm or "<tool_call>" in turn:   # no notifications without communication / a tool call cut by the piece limit: let it finish first
                    continue
                if board.pending(me):              # notification at the piece boundary, as a tool output
                    c = board.counts(me); board.last_notified[me] = dict(c); st["n_push"] += 1
                    flush(turn); turn = ""
                    inject(TOOL_TURN.format(res=notice(c))); st["transcript"].append({"role": "notification", "content": notice(c)})
                    st["events"].append({"type": "notify", "t": st["used"], "n": sum(c.values())})
                continue
            # the response ended (EOS)
            st["after_eos"] = bool(tids) and tids[-1] == self.eos
            whole = turn; flush(turn); turn = ""
            if boxed(whole):
                st["answer"], st["finish"] = boxed(whole), "stop"; board.state[me] = "finished"
                break
            if self.no_comm:                       # nobody can wake this agent: it is done, the final-answer request follows
                st["finish"] = "idle"; break
            st["n_wait"] += 1; board.state[me] = "idle"; st["events"].append({"type": "idle", "t": st["used"]})
            while True:
                if board.pending(me):
                    board.wake[me].clear(); break
                if board.quiet():
                    break
                try:
                    await asyncio.wait_for(board.wake[me].wait(), 2.0)
                except asyncio.TimeoutError:
                    pass
                board.wake[me].clear()
            if not board.pending(me):
                st["finish"] = "idle"; break
            c = board.counts(me); board.last_notified[me] = dict(c); st["n_push"] += 1; st["n_wake"] += 1
            inject((TOOL_AFTER_EOS if st["after_eos"] else TOOL_TURN).format(res=notice(c))); st["after_eos"] = False
            st["transcript"].append({"role": "notification", "content": notice(c)}); st["events"].append({"type": "wake", "t": st["used"], "n": sum(c.values())})
            board.state[me] = "working"
        else:
            pass
        flush(turn)
        if board.state[me] != "finished":
            board.state[me] = "spent" if st["finish"] in ("spent", "error") else "idle"
        if st["finish"] == "spent" and st["used"] < self.allowance and len(st["seq"]) >= work_limit:
            st["finish"] = "context"
        board.wake[me].set()   # let waiting teammates re-check quiescence
        for n in board.names:
            board.wake[n].set()
        return st

    async def final_answer(self, cl, st, seed):
        inject = FINAL_AFTER_EOS if st["after_eos"] else FINAL_TURN
        ids = self.enc(inject.format(q=FINAL_USER))
        st["seq"] += ids; st["mask"] += [0] * len(ids)
        try:
            tids, text, fin, _ = await self.complete(cl, st["seq"], self.final_tokens, seed + 99991, [])
        except Exception as e:
            st["err"] = str(e)[:200]; return
        st["seq"] += tids; st["mask"] += [1] * len(tids); st["final_used"] = len(tids)
        st["transcript"] += [{"role": "user", "content": FINAL_USER}, {"role": "assistant", "content": text.strip()}]
        st["segs"].append(text.strip())
        if boxed(text):
            st["answer"] = boxed(text)
            if st["finish"] != "error":
                st["finish"] = "final"

    async def run_team(self, k, problem, n, seed, user_extra=""):
        s = k % len(self.clients)
        async with self.sems[s]:
            names = self.rng.sample(NAME_POOL, n)
            board = Board(names)
            res = await asyncio.gather(*(self.run_agent(self.clients[s], board, names, me, problem, seed + 13 * j) for j, me in enumerate(names)))
            await asyncio.gather(*(self.final_answer(self.clients[s], st, seed + 13 * j) for j, st in enumerate(res) if st["answer"] is None and st["finish"] != "error"))
            out = []
            for st in res:
                sol = "\n\n".join(st["segs"])
                out.append({"ids": st["seq"], "mask": st["mask"], "prompt_len": st["prompt_len"], "text": sol, "answer": st["answer"], "finish": st["finish"], "err": st["err"],
                            "gen_tokens": st["used"] + st.get("final_used", 0), "agent_id": st["agent_id"], "events": st["events"], "transcript": st["transcript"],
                            "n_send": st["n_send"], "n_recv": st["n_recv"], "n_check": st["n_check"], "n_push": st["n_push"], "n_wait": st["n_wait"], "n_wake": st["n_wake"],
                            "n_bad": st["n_bad"], "rounds": st["pieces"], "log": board.log})
            return out

    async def run_batch(self, problems, n=8, seed=0, user_extra="", progress=None):
        t0 = time.time()
        out = await asyncio.gather(*(self.run_team(k, p, n, seed + 100003 * k) for k, p in enumerate(problems)))
        if progress:
            progress(f"rollout {len(problems)} teams x {n} in {time.time() - t0:.0f}s")
        return out

    async def reload_weights(self, path):
        for cl in self.clients:
            root = str(cl.base_url).rstrip("/")
            root = root[:-3] if root.endswith("/v1") else root
            r = await cl.post(root + "/collective_rpc", json={"method": "load_weights_from", "args": [path]}, timeout=600)
            r.raise_for_status()
            await cl.post(root + "/reset_prefix_cache", timeout=120)
