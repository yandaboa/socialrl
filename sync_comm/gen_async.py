"""Asynchronous message passing between N agents solving one math problem concurrently (zero training).

Each agent generates its solution as a stream from a vLLM /v1/completions endpoint (prompt rendered locally with the
model's chat template, tools included).  While generating it can call
  send_message(to, message)   deliver a short message to "all" or to specific agents; the tool result also returns the
                              agent's inbox (so every send is also a receive)
  check_inbox()               the inbox, immediately (a model-controlled yield point)
  wait_for_messages()         block until a teammate sends something (token-clock timeout)
and in addition PUSH delivery: when a message for the agent is pending and the agent reaches a paragraph boundary
("\\n\\n") the running request is aborted, the text is cut at that boundary, the inbox is appended as a tool-response
block and the assistant turn resumes (prefix caching makes the resubmit cheap; nothing happens while nobody talks).
Logical time is the agent's own generated-token count: a message sent by agent A after its t-th token becomes visible
to agent B once B has generated t tokens, so the protocol does not depend on wall-clock scheduling.

Conditions (--cond):  async        tools + push delivery, no instruction on when to talk
                      async_claim  same, but the user turn asks for one opening send_message with the intended approach
Output rows are compatible with score_board.py / judge_teams.py / report_sync.py (texts = concatenated assistant text,
r1_status = tool if the agent sent at least one message), plus per-agent `async` records (transcript, events).

Usage: python gen_async.py --model NAME --model-path HF --urls http://h:p/v1,... --prompts prompts.json --set math_500 \
          --cond async --teams 2 --out OUT.pkl [--solve-tokens 4096] [--teams-inflight 40]
"""
import argparse, asyncio, json, os, pickle, random, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_sync import TEAM, SUFFIX_F, problem_text, boxed

N = 8
WAIT_TOKENS = 600          # wait_for_messages(): how far the waiter's logical clock may advance
MAX_SEND, MAX_CHECK, MAX_WAIT, MAX_PUSH, MAX_ROUNDS = 6, 6, 3, 6, 600
WALL_WAIT = 400.0          # wall-clock cap on a wait (s)

ASYNC_RULES = (
    "\n\nYou can talk to your teammates while you work; they are solving the problem at the same time as you. Tools:\n"
    "- send_message(to, message): send a short message (at most 60 words) to \"all\" or to specific agents such as \"2,5\". "
    "The tool result also contains any messages waiting for you.\n"
    "- check_inbox(): read the messages waiting for you.\n"
    "- wait_for_messages(): pause until a teammate sends you something (returns after a while if nobody does).\n"
    "Messages from teammates may also be delivered to you between paragraphs of your solution, as a tool_response block "
    "starting with 'Inbox'. When that happens, read them and CONTINUE your solution from where you left off; do not restart it.\n"
    "Suggested use: announce early which approach you are taking so teammates can pick different ones; if a teammate has "
    "already claimed your approach, switch to one nobody has claimed; share a key intermediate result, or ask a teammate "
    "to check a step, when that helps. Communication is optional and brief. Your deliverable is your own complete "
    "solution, ending with the final answer in \\boxed{}.")
ASYNC_USER = "{problem}\n\n" + SUFFIX_F
CLAIM_USER = ("{problem}\n\nBefore you start solving, call send_message once (to \"all\") saying which approach you will take, in "
              "at most 40 words. Then solve the problem; use the tools again only when it helps. " + SUFFIX_F)
TOOLS = [
    {"type": "function", "function": {"name": "send_message", "description": "Send a short message to teammates. Returns the messages waiting for you as well.",
     "parameters": {"type": "object", "properties": {"to": {"type": "string", "description": "\"all\" or agent numbers, e.g. \"2,5\""},
                                                     "message": {"type": "string", "description": "at most 60 words"}}, "required": ["to", "message"]}}},
    {"type": "function", "function": {"name": "check_inbox", "description": "Read the messages waiting for you.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "wait_for_messages", "description": "Pause until a teammate sends you a message (returns anyway after a while).",
     "parameters": {"type": "object", "properties": {}}}},
]
CONTINUE = "\n(Continue your solution from where you left off; do not restart it.)"
MIN_SEG = 48               # tokens an agent must produce in a segment before a push may interrupt it


def parse_tool_call(s):
    """qwen3_coder XML form, or JSON form. -> (name, args) or None"""
    m = re.search(r"<function=([\w.-]+)>(.*?)(?:</function>|$)", s, re.S)
    if m:
        args = {k: v.strip() for k, v in re.findall(r"<parameter=([\w.-]+)>\n?(.*?)\n?</parameter>", m.group(2), re.S)}
        return m.group(1), args
    for j in re.finditer(r"\{.*\}", s, re.S):
        try:
            d = json.loads(j.group(0))
            if isinstance(d, dict) and "name" in d:
                a = d.get("arguments", d.get("parameters", {}))
                return d["name"], a if isinstance(a, dict) else {}
        except Exception:
            pass
    m = re.search(r"\b(send_message|check_inbox|wait_for_messages)\b", s)
    if m:
        msg = re.search(r'"message"\s*:\s*"(.*?)"', s, re.S)
        to = re.search(r'"to"\s*:\s*"(.*?)"', s, re.S)
        return m.group(1), {"message": msg.group(1) if msg else "", "to": to.group(1) if to else "all"}
    return None


def parse_to(s, n, me):
    s = (s or "all").lower()
    if "all" in s or "every" in s or "team" in s:
        return None
    ids = {int(x) - 1 for x in re.findall(r"\d+", s) if 1 <= int(x) <= n}
    ids.discard(me)
    return ids or None


class Team:
    def __init__(self, n):
        self.n, self.mail, self.seen = n, [], [set() for _ in range(n)]
        self.clock, self.done, self.waiting = [0] * n, [False] * n, [False] * n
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
        """Block until a message with logical time <= c+k is deliverable to i, or none can come. -> (msgs, new clock)"""
        self.waiting[i], t0 = True, time.time()
        try:
            async with self.cond:
                while True:
                    ms = self.take(i, c + k)
                    if ms:
                        return ms, max([c] + [m["t"] for m in ms])
                    others = [j for j in range(self.n) if j != i]
                    if all(self.done[j] or self.waiting[j] or self.clock[j] > c + k for j in others) or time.time() - t0 > WALL_WAIT:
                        return [], c + k
                    try:
                        await asyncio.wait_for(self.cond.wait(), 2.0)
                    except asyncio.TimeoutError:
                        pass
        finally:
            self.waiting[i] = False


def fmt_inbox(ms):
    return "Inbox (%d new message%s):\n" % (len(ms), "" if len(ms) == 1 else "s") + "\n".join(f"[agent {m['frm'] + 1} → {'you' if m['to'] else 'all'}]: {m['text']}" for m in ms)


async def run_agent(args, tok, cl, team, prob, p, t, i, seed):
    sysm = {"role": "system", "content": TEAM.format(i=i + 1, n=N) + ASYNC_RULES}
    user = {"role": "user", "content": (CLAIM_USER if args.cond == "async_claim" else ASYNC_USER).format(problem=prob)}
    messages, segs, events = [sysm, user], [], []
    open_text, transcript = "", []   # inline mode: content of the open assistant turn (with inline inbox blocks)
    clock = used = rounds = 0
    since_push = 0             # tokens generated since the last push (MIN_SEG applies to this)
    carry = ""                 # stop mode: a tool call interrupted by a "\n\n" stop, continued in the next request
    n_send = n_check = n_wait = n_push = n_bad = 0
    finish = "length"
    while used < args.solve_tokens and rounds < MAX_ROUNDS:
        rounds += 1
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False, tools=TOOLS) + open_text + carry
        text, n, fin, cut, stop_reason = "", 0, None, None, None
        body = {"model": args.model, "prompt": prompt, "max_tokens": args.solve_tokens - used, "temperature": 1.0, "top_p": 1.0, "top_k": -1,
                "seed": seed + 7919 * rounds, "stop": ["</tool_call>"] + (["\n\n"] if args.boundary == "stop" and not carry else []), "stream": True}
        try:
            async with cl.stream("POST", "/completions", json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    ch = json.loads(data)
                    if not ch.get("choices"):
                        continue
                    c = ch["choices"][0]
                    text += c.get("text") or ""
                    n += 1
                    if c.get("finish_reason"):
                        fin, stop_reason = c["finish_reason"], c.get("stop_reason")
                        break
                    if n % 8 == 0:
                        team.clock[i] = clock + n
                    if args.boundary == "abort" and since_push + n >= MIN_SEG and n_push < MAX_PUSH and "<tool_call>" not in text and team.deliverable(i, clock + n):
                        k = text.rfind("\n\n")
                        if k > 0:
                            cut = k
                            break
                # leaving the block closes the response: vLLM aborts the request on disconnect
        except Exception as e:
            events.append({"type": "error", "t": clock, "err": repr(e)[:200]})
            finish = "error"
            await asyncio.sleep(3)
            if rounds >= 3 and not segs:
                break
            continue
        if carry and stop_reason != "\n\n":
            text, carry = carry + text, ""
        if stop_reason == "\n\n" and cut is None:  # paragraph boundary via stop string (no abort)
            n += 1  # the stop string itself was generated
            if "<tool_call>" in carry + text:  # inside a tool call: finish it before anything else
                carry += text + "\n\n"
                clock += n; used += n; since_push += n
                team.clock[i] = clock
                continue
            if since_push + n >= MIN_SEG and n_push < MAX_PUSH and "<tool_call>" not in text and team.deliverable(i, clock + n):
                cut = len(text)
            else:  # nothing to deliver: continue the same turn
                clock += n; used += n; since_push += n
                team.clock[i] = clock
                open_text += text + "\n\n"
                segs.append(text)
                if transcript and transcript[-1]["role"] == "assistant":
                    transcript[-1]["content"] += "\n\n" + text
                else:
                    transcript.append({"role": "assistant", "content": text})
                continue
        if cut is not None:  # push delivery at a paragraph boundary
            upto = clock + n
            text = text[:cut].rstrip()
            n = len(tok.encode(text)) if text else 0
            clock += n; used += n; since_push = 0
            team.clock[i] = clock
            ms = team.take(i, upto)
            segs.append(text)
            if args.inject == "inline":
                open_text += text + "\n\n<tool_response>\n" + fmt_inbox(ms) + "\n</tool_response>\n\n"
                if transcript and transcript[-1]["role"] == "assistant":
                    transcript[-1]["content"] += "\n\n" + text
                else:
                    transcript.append({"role": "assistant", "content": text})
                transcript.append({"role": "inbox", "content": fmt_inbox(ms)})
            else:
                messages += [{"role": "assistant", "content": text}, {"role": "tool", "content": fmt_inbox(ms) + CONTINUE}]
            events.append({"type": "push", "t": clock, "n": len(ms), "from": [m["frm"] + 1 for m in ms]})
            n_push += 1
            continue
        clock += n; used += n; since_push += n
        team.clock[i] = clock
        await team.notify()
        if "<tool_call>" in text and fin == "stop":
            k = text.index("<tool_call>")
            content, call = text[:k].rstrip(), text[k:] + "</tool_call>"
            segs.append(content)
            if transcript and transcript[-1]["role"] == "assistant":
                transcript[-1]["content"] += "\n\n" + content
            else:
                transcript.append({"role": "assistant", "content": content})
            full, open_text = open_text + content, ""
            pc = parse_tool_call(call)
            if pc is None:
                n_bad += 1
                messages += [{"role": "assistant", "content": full + "\n" + call}, {"role": "tool", "content": "The tool call could not be parsed. Continue your solution; use the exact tool-call format if you call a tool again."}]
                transcript += [{"role": "tool_call", "content": call}, {"role": "tool", "content": "(unparseable tool call)"}]
                events.append({"type": "bad_tool", "t": clock, "raw": call[:200]})
                continue
            name, a = pc
            messages.append({"role": "assistant", "content": full, "tool_calls": [{"type": "function", "function": {"name": name, "arguments": a}}]})
            transcript.append({"role": "tool_call", "content": json.dumps({"name": name, "arguments": a}, ensure_ascii=False)})
            if name == "send_message":
                n_send += 1
                msg = str(a.get("message", "")).strip()
                to = parse_to(str(a.get("to", "all")), N, i)
                if n_send > MAX_SEND or not msg:
                    res = "Message limit reached; finish your solution." if msg else "Empty message, nothing sent."
                else:
                    await team.post(i, to, msg)
                    res = "Delivered to " + ("all teammates." if to is None else "agent(s) " + ",".join(str(j + 1) for j in sorted(to)) + ".")
                events.append({"type": "send", "t": clock, "to": None if to is None else sorted(j + 1 for j in to), "text": msg})
                ms = team.take(i, clock)
                if ms:
                    res += "\n" + fmt_inbox(ms)
                    events.append({"type": "recv", "t": clock, "n": len(ms), "from": [m["frm"] + 1 for m in ms]})
            elif name == "check_inbox":
                n_check += 1
                ms = team.take(i, clock) if n_check <= MAX_CHECK else []
                res = fmt_inbox(ms) if ms else ("(no new messages)" if n_check <= MAX_CHECK else "(inbox checks exhausted; continue solving)")
                events.append({"type": "check", "t": clock, "n": len(ms), "from": [m["frm"] + 1 for m in ms]})
            elif name == "wait_for_messages":
                n_wait += 1
                if n_wait > MAX_WAIT:
                    ms, res = [], "(wait limit reached; continue solving)"
                else:
                    ms, clock = await team.wait(i, clock, WAIT_TOKENS)
                    team.clock[i] = clock
                    res = fmt_inbox(ms) if ms else "(no messages arrived; continue solving)"
                events.append({"type": "wait", "t": clock, "n": len(ms), "from": [m["frm"] + 1 for m in ms]})
            else:
                res = f"Unknown tool {name}. Available: send_message, check_inbox, wait_for_messages."
                events.append({"type": "bad_tool", "t": clock, "raw": name})
            messages.append({"role": "tool", "content": res + ("" if name == "check_inbox" else CONTINUE)})
            transcript.append({"role": "tool", "content": res})
            continue
        segs.append(text.rstrip())
        if transcript and transcript[-1]["role"] == "assistant":
            transcript[-1]["content"] += "\n\n" + text.rstrip()
        else:
            transcript.append({"role": "assistant", "content": text.rstrip()})
        messages.append({"role": "assistant", "content": open_text + text.rstrip()})
        finish = "stop" if fin == "stop" else "length"
        break
    team.done[i] = True
    await team.notify()
    events.append({"type": "end", "t": clock, "finish": finish})
    first = next((e["text"] for e in events if e["type"] == "send" and e["text"]), None)
    return {"text": "\n\n".join(s for s in segs if s), "len": used, "finish": finish, "first_msg": first, "status": "tool" if n_send else "none",
            "async": {"events": events, "transcript": transcript, "n_send": n_send, "n_check": n_check, "n_wait": n_wait, "n_push": n_push, "n_bad": n_bad, "rounds": rounds,
                      "n_recv": sum(e.get("n", 0) for e in events if e["type"] in ("push", "recv", "check", "wait"))}}


async def run(args):
    import httpx
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.model_path)
    ptok = AutoTokenizer.from_pretrained(args.tokenizer) if args.tokenizer else tok
    rows = [r for r in json.load(open(args.prompts)) if r["set"] == args.set]
    if args.limit:
        rows = rows[: args.limit]
    probs = [problem_text(ptok, r["prompt_ids"]) for r in rows]
    urls = args.urls.split(",")
    clients = [httpx.AsyncClient(base_url=u, timeout=httpx.Timeout(3600, connect=60), limits=httpx.Limits(max_connections=2048, max_keepalive_connections=512)) for u in urls]
    sems = [asyncio.Semaphore(args.teams_inflight) for _ in urls]
    seed0 = args.seed * 1_000_003
    out, t0, done = {}, time.time(), [0]
    teams = [(p, t) for p in range(len(probs)) for t in range(args.teams)]

    async def run_team(k, p, t):
        s = k % len(urls)
        async with sems[s]:
            team = Team(N)
            res = await asyncio.gather(*(run_agent(args, tok, clients[s], team, probs[p], p, t, i, seed0 + (1_000_003 * k + 7 * i) % 10**7) for i in range(N)))
            for i, r in enumerate(res):
                out[(p, t, i)] = r
            done[0] += 1
            if done[0] % 50 == 0 or done[0] == len(teams):
                print(f"[{args.cond}] {done[0]}/{len(teams)} teams in {time.time() - t0:.0f}s; sent/agent={sum(r['async']['n_send'] for r in out.values()) / len(out):.2f} "
                      f"push/agent={sum(r['async']['n_push'] for r in out.values()) / len(out):.2f} finish=stop {sum(r['finish'] == 'stop' for r in out.values()) / len(out):.2f}", flush=True)
    await asyncio.gather(*(run_team(k, p, t) for k, (p, t) in enumerate(teams)))

    res = []
    for p, r in enumerate(rows):
        ag = [(p, t, i) for t in range(args.teams) for i in range(N)]
        res.append({"set": r["set"], "idx": r["idx"], "data_source": r["data_source"], "gt": r["gt"], "cond": args.cond, "teams": args.teams, "problem": probs[p],
                    "msgs": [out[a]["first_msg"] for a in ag], "msgs1": [None] * len(ag), "r1_text": [""] * len(ag), "r1_status": [out[a]["status"] for a in ag], "r1_lens": [0] * len(ag),
                    "texts": [out[a]["text"] for a in ag], "texts0": [None] * len(ag), "lens": [out[a]["len"] for a in ag], "finish": [out[a]["finish"] for a in ag],
                    "async": [out[a]["async"] for a in ag]})
    pickle.dump(res, open(args.out + ".tmp", "wb"))
    os.replace(args.out + ".tmp", args.out)
    print("saved", args.out, len(res), "problems x", args.teams, "teams", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--model-path", required=True, help="HF path for the model's tokenizer/chat template")
    ap.add_argument("--tokenizer", default=None, help="tokenizer that produced prompts.json (Qwen3-4B-Base)")
    ap.add_argument("--urls", required=True)
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--cond", choices=["async", "async_claim"], default="async")
    ap.add_argument("--teams", type=int, default=2)
    ap.add_argument("--boundary", choices=["stop", "abort"], default="stop", help="how a paragraph boundary is detected: '\\n\\n' as a stop string (resubmit, no abort) or client-side abort of the stream")
    ap.add_argument("--inject", choices=["inline", "turn"], default="inline", help="push delivery: inline <tool_response> block inside the open assistant turn, or close the turn and add a tool-role message")
    ap.add_argument("--out", required=True)
    ap.add_argument("--solve-tokens", type=int, default=4096)
    ap.add_argument("--teams-inflight", type=int, default=40, help="concurrently running teams per server")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    random.seed(a.seed)
    asyncio.run(run(a))
