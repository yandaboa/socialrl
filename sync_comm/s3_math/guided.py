"""Guided generation of math team demonstrations: the script plays the protocol, the model writes the content.

The maze demonstrations came from a scripted expert. Mathematics has no scripted solver, and the base model follows a written
protocol in about 1% of histories, so here the two are combined inside the live s^3 harness (same board, notifications and
token accounting as async_rl/s3_rollout.py):

  script (forced text, supervised in SFT like any other assistant token)
      the opening words of the plan, every tool call (CLAIM, read_messages, REPORT), the line that sums up what was read
      and says keep / switch
  model (sampled from the base model in context)
      the plan's two or three methods, the text of each CLAIM, all of the mathematics, the final answer

One agent, in order:
  1. plan     "Possible methods:" + a short list written by the model
  2. claim    message(all, "CLAIM: <method> | <idea>"), text written by the model, checked against the template
  3. read     every unread-message notification is followed by read_messages, then one scripted line: what was read and the
              decision. Overlap rule: if a teammate with a SMALLER agent number holds the same method, this agent switches to a
              method that nobody it has read has claimed, if the model can name one in two tries; if it cannot, it says so and
              stays (the maze rule: when every door is claimed, join a claimed one). Otherwise it keeps its own. "Same
              method" is decided by the judge (metrics.judge_groups) on the claim texts. Each decision is logged as a
              `decide` event (switch | stay | keep_lower_number | keep).
  4. solve    free generation; the model cannot open a tool call itself (those tokens are masked out), so every call in a
              demonstration sits at a protocol point
  5. report   when the model ends its response with a boxed answer, the script inserts message(all, "REPORT: <method> |
              answer: <answer>") before the paragraph that states the answer, then that paragraph closes the response
An agent that ends without an answer, or runs out of allowance, goes through the harness's final-answer request as usual; such
histories are not kept for training (filter_bc.py).

Forced tokens count against the allowance like generated ones. The returned mask marks every assistant-side token (forced or
sampled), which is what SFT supervises."""
import asyncio, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.dirname(HERE)
for p in (HERE, SYNC, os.path.join(SYNC, "async_rl")):
    if p not in sys.path:
        sys.path.insert(0, p)
from s3_rollout import S3Rollout, system_prompt, TOOL_TURN, NAME_POOL  # noqa: E402
from gen_s3 import Board, notice, TOOLS  # noqa: E402
from gen_sync import SUFFIX  # noqa: E402
from protocol import parse_message  # noqa: E402
from metrics import judge_groups, lex_groups  # noqa: E402

CALL_MSG = "<tool_call>\n<function=message>\n<parameter=to>\nall\n</parameter>\n<parameter=text>\n"
CALL_END = "\n</parameter>\n</function>\n</tool_call>"
CALL_READ = "<tool_call>\n<function=read_messages>\n</function>\n</tool_call>"
PLAN_HEAD = "Possible methods:\n1."
CLAIM_OK = re.compile(r"^[^|\n]{3,90}\|[^|\n]{8,240}$")


def boxed_spans(s):
    """[(start, end, content)] of every \\boxed{...} in s with balanced braces (gen_sync.boxed misses answers nested two deep)"""
    out, i = [], 0
    while True:
        i = s.find("\\boxed{", i)
        if i < 0:
            return out
        j, d = i + 7, 1
        while j < len(s) and d:
            d += {"{": 1, "}": -1}.get(s[j], 0); j += 1
        if d == 0:
            out.append((i, j, s[i + 7:j - 1].strip()))
        i = j


class Guided(S3Rollout):
    def __init__(self, tok, urls, model, judge_url=None, judge_model="judge", **kw):
        super().__init__(tok, urls, model, **kw)
        ban = [tok.convert_tokens_to_ids(t) for t in ("<tool_call>", "</tool_call>", "<tool_response>", "</tool_response>", "<|im_start|>", "<think>", "</think>")]
        self.extra_body = {"logit_bias": {str(i): -100 for i in ban}}
        self.eos_ids = {self.eos, tok.convert_tokens_to_ids("<|endoftext|>")}
        self.judge = None
        if judge_url:
            from openai import AsyncOpenAI
            self.judge = AsyncOpenAI(base_url=judge_url, api_key=os.environ.get("JUDGE_API_KEY") or "EMPTY", timeout=300)
            self.jsem, self.judge_model = asyncio.Semaphore(48), judge_model
        self.stats = {"claim_retries": 0, "claim_fail": 0, "switch": 0, "stay": 0, "judge_fallback": 0}

    async def groups(self, problem, claims):
        g = await judge_groups(self.judge, self.jsem, self.judge_model, problem, claims) if self.judge else None
        if g is None:
            self.stats["judge_fallback"] += 1
            g = lex_groups(claims)
        return g

    async def run_agent(self, cl, board, names, me, problem, seed):
        tok = self.tok
        prompt = tok.apply_chat_template([{"role": "system", "content": system_prompt(me, self.allowance, self.maxlen, False, self.prompt_name, len(names))},
                                          {"role": "user", "content": f"{problem}\n\n{SUFFIX}"}], tokenize=False, add_generation_prompt=True, enable_thinking=False, tools=TOOLS)
        pids = self.enc(prompt)
        st = {"seq": list(pids), "mask": [0] * len(pids), "prompt_len": len(pids), "segs": [], "transcript": [], "events": [], "used": 0, "pieces": 0, "after_eos": False,
              "answer": None, "finish": "spent", "err": None, "agent_id": me, "n_send": 0, "n_recv": 0, "n_check": 0, "n_push": 0, "n_wait": 0, "n_wake": 0, "n_bad": 0, "guided": {}}
        work_limit = len(pids) + self.resp_max - self.final_tokens - 256
        num = lambda a: int(a.split("_")[1])
        mine = {"method": None, "idea": None}       # current claim
        known = {}                                  # teammate -> its latest claim, as read
        calls = [0]

        def put(text, sup=1, role=None):
            """append text to the sequence; sup=1: assistant-side (counts against the allowance, supervised)"""
            ids = self.enc(text)
            st["seq"] += ids; st["mask"] += [sup] * len(ids)
            if sup:
                st["used"] += len(ids)
            if role:
                st["transcript"].append({"role": role, "content": text.strip() if role == "assistant" else text})
                if role == "assistant" and text.strip():
                    st["segs"].append(text.strip())

        def tool_result(res):
            st["seq"] += self.enc(TOOL_TURN.format(res=res)); st["mask"] = st["mask"] + [0] * (len(st["seq"]) - len(st["mask"]))

        def room(n):
            return st["used"] + n < self.allowance and len(st["seq"]) + n < work_limit

        async def sample(max_tokens, stop):
            calls[0] += 1
            tids, text, fin, sr = await self.complete(cl, st["seq"], max_tokens, seed + 7919 * calls[0], stop)
            return tids, text, fin

        async def send(text):
            put("<tool_call>\n<function=message>\n<parameter=to>\nall\n</parameter>\n<parameter=text>\n" + text + CALL_END, 1)
            st["transcript"].append({"role": "tool_call", "content": CALL_MSG + text + CALL_END})
            rc = board.send(me, None, text, st["used"]); st["n_send"] += 1
            st["events"].append({"type": "send", "t": st["used"], "to": "all", "text": text})
            res = f"Delivered to all teammates ({len(rc)} recipient{'s' if len(rc) != 1 else ''}). Sending does not read incoming messages."
            pend = board.pending(me)
            if pend:
                c = board.counts(me); res += "\n" + notice(c); board.last_notified[me] = dict(c); st["n_push"] += 1
            tool_result(res); st["transcript"].append({"role": "tool", "content": res})
            return pend

        async def draft_claim(prefix, avoid, tries):
            """sample a claim text after (sequence + prefix + forced call header) without committing anything.
            -> (claim or None, ok): ok is False when no sampled claim both fits the template and differs from every claim in avoid"""
            head = self.enc(prefix + CALL_MSG + "CLAIM:")
            first = None
            for attempt in range(tries):
                calls[0] += 1
                tids, text, fin, sr = await self.complete(cl, st["seq"] + head, 80, seed + 7919 * calls[0] + 31 * attempt, ["\n", "</parameter>"])
                text = text.replace("</parameter>", "").strip()
                if not CLAIM_OK.match(text):
                    self.stats["claim_retries"] += 1; continue
                method, idea = [x.strip() for x in text.split("|", 1)]
                cand = {"method": method, "idea": " ".join(idea.split())}
                first = first or cand
                if avoid:
                    g = await self.groups(problem, [cand] + avoid)
                    if g[0] in g[1:]:
                        self.stats["claim_retries"] += 1; continue
                return cand, True
            return first, False

        async def plan_claim(prefix, avoid):
            """switch to one of the agent's own listed methods that the judge puts with no claim in avoid: the script names it,
            the model writes the key idea. -> claim or None"""
            cands = [{"method": it, "idea": ""} for it in st["guided"].get("plan_list", [])]
            if not cands:
                return None
            g = await self.groups(problem, cands + avoid)
            def words(x):
                return {w[:6] for w in re.findall(r"[a-z]{3,}", x.lower())} - {"method", "using", "use", "the", "and", "with", "argume", "approa"}
            def near(x, y):       # the judge sees only a name here, so near-identical names are ruled out by their words as well
                wx, wy = words(x), words(y)
                return bool(wx and wy) and len(wx & wy) / min(len(wx), len(wy)) >= 0.5
            free = [c for c, gi in zip(cands, g) if gi not in g[len(cands):] and not any(near(c["method"], o["method"]) for o in avoid)]
            for c in free[:2]:
                calls[0] += 1
                tids, text, fin, sr = await self.complete(cl, st["seq"] + self.enc(prefix + CALL_MSG + "CLAIM: " + c["method"] + " |"), 70, seed + 7919 * calls[0], ["\n", "</parameter>"])
                idea = " ".join(text.replace("</parameter>", "").split())
                if 8 <= len(idea) <= 240 and "|" not in idea:
                    self.stats["switch_plan"] = self.stats.get("switch_plan", 0) + 1
                    return {"method": c["method"], "idea": idea}
            return None

        async def commit_claim(c):
            mine.update(c)
            return await send(f"CLAIM: {c['method']} | {c['idea']}")

        async def read_and_decide(solving=True):
            """forced read_messages, then the scripted line: what was read, keep or switch. Returns False if the agent cannot go on."""
            while True:
                put(CALL_READ, 1); st["transcript"].append({"role": "tool_call", "content": CALL_READ})
                ms = board.read(me); st["n_recv"] += 1
                res = "\n".join(f"[{m['from']}]: {m['text']}" for m in ms) if ms else "(no unread messages)"
                st["events"].append({"type": "read", "t": st["used"], "n": len(ms), "from": [m["from"] for m in ms]})
                tool_result(res); st["transcript"].append({"role": "tool", "content": res})
                parts, new_claims, reports = [], [], []
                for m in ms:
                    p = parse_message(m["text"])
                    if p[0] == "claim":
                        known[m["from"]] = {"method": p[1], "idea": p[2]}; new_claims.append(m["from"]); parts.append(f"{m['from']} takes {p[1]}")
                    elif p[0] == "report" and p[2] == "answer":
                        reports.append(m["from"]); parts.append(f"{m['from']} reports answer {p[3]} by {p[1]}")
                    elif p[0] == "report":
                        parts.append(f"{m['from']} reports a dead end with {p[1]}")
                    else:
                        parts.append(f"{m['from']} says: {m['text'][:120]}")
                line = "Read: " + "; ".join(parts) + "." if parts else "Nothing new."
                new = None
                if solving and new_claims and mine["method"]:
                    cs = [known[x] for x in new_claims]
                    g = await self.groups(problem, [dict(mine)] + cs)
                    same = [x for x, gi in zip(new_claims, g[1:]) if gi == g[0]]
                    lower = sorted((x for x in same if num(x) < num(me)), key=num); higher = [x for x in same if num(x) > num(me)]
                    if lower:           # the lower number keeps the method: switch if this agent can name a method nobody it has read holds
                        sw = line + f" {lower[0]} has claimed my method ({mine['method']}) and has the smaller number, so I switch to a method nobody has claimed."
                        new, ok_new = None, False
                        if room(260):
                            avoid = list(known.values()) + [dict(mine)]
                            new = await plan_claim(sw + "\n\n", avoid); ok_new = new is not None
                            if not ok_new:
                                new, ok_new = await draft_claim(sw + "\n\n", avoid, 2)
                        if ok_new:
                            line = sw; self.stats["switch"] += 1
                            st["events"].append({"type": "decide", "t": st["used"], "kind": "switch", "other": lower[0]})
                        else:
                            new = None; self.stats["stay"] = self.stats.get("stay", 0) + 1
                            line += f" {lower[0]} has claimed my method ({mine['method']}) and has the smaller number, but I have no other method that nobody has claimed, so I stay with it."
                            st["events"].append({"type": "decide", "t": st["used"], "kind": "stay", "other": lower[0]})
                    elif higher:
                        line += f" {higher[0]} has claimed my method too, but I have the smaller number, so I keep {mine['method']}."
                        st["events"].append({"type": "decide", "t": st["used"], "kind": "keep_lower_number", "other": higher[0]})
                    else:
                        line += f" None of these is my method, so I keep {mine['method']}."
                        st["events"].append({"type": "decide", "t": st["used"], "kind": "keep"})
                elif solving and reports:
                    line += " I continue with my own method."
                put(line + "\n\n", 1, "assistant")
                pend = False
                if new:
                    pend = await commit_claim(new)
                if not (pend or board.pending(me)):
                    return True
                if not pend:        # a message arrived meanwhile: it is announced like any other notification
                    c = board.counts(me); board.last_notified[me] = dict(c); st["n_push"] += 1
                    tool_result(notice(c)); st["transcript"].append({"role": "notification", "content": notice(c)})
                    st["events"].append({"type": "notify", "t": st["used"], "n": sum(c.values())})
                if not room(120):
                    return False

        try:
            # 1. plan
            put(PLAN_HEAD, 1)
            tids, text, fin = await sample(150, ["\n\n"])
            text = text.rstrip()
            if fin == "length" and "\n" in text:
                text = text[: text.rfind("\n")]
            st["seq"] += self.enc(text + "\n\n"); st["mask"] += [1] * (len(st["seq"]) - len(st["mask"])); st["used"] += len(tids)
            st["transcript"].append({"role": "assistant", "content": PLAN_HEAD + text}); st["segs"].append(PLAN_HEAD + text)
            st["guided"]["plan_items"] = 1 + len(re.findall(r"^\s*[2-9][.)]", text, re.M))
            items = []
            for ln in ("1." + text).split("\n"):
                mm = re.match(r"^\s*\d[.)]\s*(.+)$", ln)
                if mm:
                    it = re.split(r"\s[–—-]\s|:\s|\s\(", mm[1].replace("*", "").replace('"', "").strip())[0].strip(" .:;")
                    if 3 <= len(it) <= 90 and "|" not in it:
                        items.append(it)
            st["guided"]["plan_list"] = items[:5]
            # 2. claim
            first, _ = await draft_claim("", [], 4)
            if first is None:
                self.stats["claim_fail"] += 1
                raise RuntimeError("no valid claim")
            pend = await commit_claim(first)
            ok = True
            if pend:
                ok = await read_and_decide()
            # 4. solve
            done = False
            while ok and not done and room(64):
                st["pieces"] += 1
                max_new = min(self.allowance - st["used"], work_limit - len(st["seq"]))
                tids, text, fin, sr = await self.complete_stream(cl, st["seq"], max_new, seed + 7919 * (1000 + st["pieces"]), [], lambda t: board.pending(me))
                core = tids[:-1] if tids and tids[-1] in self.eos_ids else tids
                ended = fin == "stop" or (tids and tids[-1] in self.eos_ids)
                if not ended:
                    st["seq"] += tids; st["mask"] += [1] * len(tids); st["used"] += len(tids)
                    seg = tok.decode(tids, skip_special_tokens=True)
                    st["transcript"].append({"role": "assistant", "content": seg.strip()}); st["segs"].append(seg.strip())
                    if board.pending(me) and room(160):
                        c = board.counts(me); board.last_notified[me] = dict(c); st["n_push"] += 1
                        tool_result(notice(c)); st["transcript"].append({"role": "notification", "content": notice(c)})
                        st["events"].append({"type": "notify", "t": st["used"], "n": sum(c.values())})
                        ok = await read_and_decide()
                        continue
                    break                                   # allowance or context spent
                text = tok.decode(core, skip_special_tokens=True)
                sp = boxed_spans(text)
                if not sp or not sp[0][2]:                  # ended without an answer
                    put(text, 1, "assistant"); st["finish"] = "idle"; done = True; break
                # 5. report, then the paragraph that states the answer (cut at the end of the line that holds the first boxed answer)
                k, e, ans = sp[0]
                p = text.rfind("\n\n", 0, k)
                nl = text.find("\n", e)
                head, tail = (text[:p] if p >= 0 else ""), text[(p + 2 if p >= 0 else 0):(nl if nl >= 0 else len(text))]
                if head.strip():
                    put(head.rstrip() + "\n\n", 1, "assistant")
                pend = await send(f"REPORT: {mine['method']} | answer: {ans}")
                if pend and room(200 + len(self.enc(tail))):
                    await read_and_decide(solving=False)
                st["seq"] += self.enc(tail.strip()) + [self.eos]; st["mask"] += [1] * (len(st["seq"]) - len(st["mask"])); st["used"] += len(core) - len(self.enc(head)) if head else len(core)
                st["transcript"].append({"role": "assistant", "content": tail.strip()}); st["segs"].append(tail.strip())
                st["answer"], st["finish"], st["after_eos"] = ans, "stop", True
                board.state[me] = "finished"; done = True
        except Exception as e:
            st["finish"], st["err"] = "error", repr(e)[:200]
        if board.state[me] != "finished":
            board.state[me] = "spent"
        for n in board.names:
            board.wake[n].set()
        return st
