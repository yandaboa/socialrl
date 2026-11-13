"""s^3 ("Simple Scaling of Swarms", scalingswarms.com) message-passing harness, re-implemented for team-of-N math solving.

Faithful to Appendix F/G of the paper, zero training:
  tools      message(to, text)        deliver immediately to one teammate (by name) or "all"; sending does not read
             read_messages()          return up to 16 unread messages with senders, marking them read
             check_notifications()    unread counts by sender (the harness also pushes this output on every arrival)
  names      N distinct names sampled from agent_1..agent_64; every agent sees its teammates in a shuffled order
  pieces     generation is requested in pieces of at most 1024 tokens; a piece ends early at a tool call or end of
             response; otherwise the agent continues from its exact prefix.  A notification (unread counts by sender,
             never contents) is appended as a tool output at the next piece boundary when the counts changed.
  idleness   a response that ends without a tool call makes the agent idle (no tokens spent); a new message wakes it.
             A response containing a final \\boxed{} answer finishes the agent.
  episode    ends when every agent is finished or idle (nothing pending) or allowances are spent; each agent that has
             not answered is then asked once for its final answer with a reserved 1024-token allowance.
Conditions (--cond): s3 (full harness), s3_nocomm (same prompts with the messaging text and tools removed; the paper's
"- communication" control).  Output rows are compatible with score_board.py / judge_teams.py / report_sync.py.

Usage: python gen_s3.py --model NAME --model-path HF --urls http://h:p/v1,... --prompts prompts.json --set math_500 \
          --cond s3 --teams 2 --n 8 --out OUT.pkl [--allowance 4096] [--piece 1024]
"""
import argparse, asyncio, json, os, pickle, random, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_sync import SUFFIX, problem_text, boxed
from gen_async import parse_tool_call

NAME_POOL = [f"agent_{i}" for i in range(1, 65)]
MAX_READ = 16
# ---- prompts (collaboration prompt, notification rules and idleness rules quoted from the paper, Appendix G) ----
COLLAB = ("You are a decentralized team working together to solve the SAME complete task as efficiently as possible. Everyone has the "
          "full task and a private reasoning history. The task tools specify which artifacts or environment state, if any, are shared. "
          "There is no leader or assigned specialist. Any member's success solves the task for the team; optimization follows the task's "
          "stated candidate-selection and scoring rule. Choose whether communication will help this task. You may work independently, "
          "start useful task work immediately, or propose collaboration through message when it is useful. No opening message, role "
          "assignment, negotiation, or consensus is required. Invite complementary approaches, and tell partners which part you are "
          "investigating so they can avoid duplicating it. Share partial observations, tentative hypotheses, promising directions, "
          "counterexample candidates, failed attempts and dead ends, clearly distinguishing guesses from checked facts. Keep messages "
          "concise and avoid repeating identical updates, but do not treat uncertainty as a reason to stay silent. Ordinary assistant "
          "prose is private: only calling message sends information. This protocol applies unchanged across tasks.")
TASK = ("You are solving a math problem. Every teammate has the same problem and works in its own private context; nothing is shared "
        "except messages. The team succeeds if at least one agent's final answer is correct, and the team's result is strongest when "
        "its agents reach correct answers by different solution approaches, so dividing the approaches among you is worthwhile. "
        "There is no limit on messages; only your token allowance limits how much you can do, so keep each step short. When you are "
        "done, end your response with your final answer within \\boxed{}. If you end a response without a tool call and without a "
        "final answer, you wait until a partner sends you a message.")
NOTIF_RULES = ("While you are working, we will immediately notify you whenever another agent sends you a message, interrupting your "
               "current generation if needed. Notifications show unread-message counts by sender. If you have no unread-message "
               "notification, there is no need to check your inbox. Use read_messages when notified; do not repeatedly poll an empty "
               "inbox. You can continue reasoning or doing useful work while waiting for a notification.")
IDLE_RULES = ("A complete tool call runs immediately and you receive its result. If you end a response without a tool call or final "
              "answer, you become idle: no tokens are spent while waiting, and a new peer message wakes you. If everyone is idle or "
              "finished, you will be asked for your final answer once. Do not repeat statements merely to keep yourself active.")
NOCOMM = "You explore independently. No messaging or shared notes are available."
COORD = "Coordinate approaches with your teammates."
COORD_MIN = "Coordinate approaches with your teammates; the message tools are the only way to talk to them."
# s3_goal: same free-form protocol and tools; the system prompt only states the team's actual objective (mean correctness x
# distinct approaches / team size) and asks the team to maximize it.  No rules about how or when to communicate.
TASK_GOAL = ("You are solving a math problem with teammates. Every teammate has the same problem and works in its own private context; "
             "nothing is shared except messages. Your team's score is the average correctness of its agents' final answers multiplied by "
             "the number of different solution approaches the team used, divided by the team size. Work with your teammates to make "
             "that score as high as you can; the message tools are the only way to talk to them. Only your token allowance limits how "
             "much you can do. When you are done, end your response with your final answer within \\boxed{}. If you end a response "
             "without a tool call and without a final answer, you wait until a partner sends you a message.")
# Merged protocol (--cond s3o_*): one opening round, then the usual free-form messaging.  Every agent's first step is one message
# to all with its plan; when all four have posted (or declined) each agent sees the others' plans and carries on.  The prompts
# below differ only in how they encourage talking afterwards; none prescribes what to say.
GOAL_CORE = ("You are solving a math problem with teammates. Every teammate has the same problem and works in its own private context; "
             "nothing is shared except messages. Your team's score is the average correctness of its agents' final answers multiplied by "
             "the number of different solution approaches the team used, divided by the team size. Work with your teammates to make "
             "that score as high as you can; the message tools are the only way to talk to them.")
OPEN_RULE = ("The task begins with an opening round: your first step is to send one short message to all saying how you plan to approach "
             "the problem. You will then see what each teammate plans before you continue. After that, message anyone at any time.")
GOAL_TAIL = ("Only your token allowance limits how much you can do. When you are done, end your response with your final answer within "
             "\\boxed{}. If you end a response without a tool call and without a final answer, you wait until a partner sends you a message.")
ENCOURAGE = {
    "s3o_goal": "",
    "s3o_talk": ("Keep talking as you work. Tell teammates what you are trying and what you have found, ask them questions, and respond to what "
                 "they tell you: a short message costs little and can change what a teammate does next."),
    "s3o_pair": ("Treat the opening plans as a starting point, not a commitment. If your plan overlaps with a teammate's, sort it out with that "
                 "teammate directly, and keep checking in with individual teammates as you go: you can message one teammate by name as well as all."),
}
# s3o_old: the Nov 3 forced sharing-round prompt (gen_sync.py TEAM + TOOL_RULES + R2_USER) carried into the merged protocol.
# s3o_new: same team strategy stated once, with no protocol steps and nothing about how or when to communicate.
OLD_TEAM = ("You are one of a team of {n} agents. All {n} agents receive the same math problem and solve it in parallel, each in its own "
            "private context; nothing is shared except messages. The team's score is highest when its agents reach correct solutions by "
            "DIFFERENT approaches, so the team wants to spread its bets across methods rather than have everyone try the same one.")
OLD_RULES = ("Protocol: (1) think briefly about the problem and decide which approach you will take; (2) send one message to all with your "
             "intended approach in at most 60 words, naming the method and its key idea. Do NOT solve the problem before sending it. After "
             "every agent has shared, you will see your teammates' messages and then write your full solution. You can keep messaging "
             "teammates while you work.")
OLD_STEP2 = ("Now write your full solution to the problem. Make your approach as unique as possible relative to your teammates' strategies: "
             "keep the approach you announced if nobody else claimed it, otherwise switch to a method the team has not covered.")
NEW_TEAM = ("You are one of a team of {n} agents. All {n} agents receive the same math problem and solve it in parallel, each in its own "
            "private context; nothing is shared except messages. The team's score is highest when its agents reach correct solutions by "
            "DIFFERENT approaches, so the team wants to spread its bets across methods rather than have everyone try the same one. A method "
            "a teammate is already pursuing adds little to the team; a method nobody else is trying adds a lot. Once you know what your "
            "teammates are doing, take the approach that is still uncovered, even if it is not the first one you thought of.")
# s3o_coord: the same team strategy, framed as something the team works out together (agents can talk back and forth), so that two
# agents do not both abandon a good method or both jump to the same new one.
COORD_TEAM = ("You are one of a team of {n} agents. All {n} agents receive the same math problem and solve it in parallel, each in its own "
              "private context; nothing is shared except messages. The team's score is highest when its agents reach correct solutions by "
              "DIFFERENT approaches, so the team wants to spread its bets across methods rather than have everyone try the same one. "
              "Coordinate with your teammates so that between you the team covers several different approaches. When two of you are "
              "heading the same way, work out between you who keeps that approach and who takes another, so that a good method is "
              "never dropped by everyone and no two of you switch to the same thing.")
# s3o_who: the team framing plus one short sentence; nothing about overlaps or how to settle them.
WHO_TEAM = ("You are one of a team of {n} agents. All {n} agents receive the same math problem and solve it in parallel, each in its own "
            "private context; nothing is shared except messages. The team's score is highest when its agents reach correct solutions by "
            "DIFFERENT approaches, so the team wants to spread its bets across methods rather than have everyone try the same one. "
            "Work out with your teammates who uses which approach.")
OPEN_AFTER = {"s3o_old": OLD_STEP2}      # appended to the opening tool result, after the teammates' plans
FINAL_USER = "Submit your final answer now. Reply with your solution's final answer within \\boxed{}. The messaging phase has ended."
TOOLS = [
    {"type": "function", "function": {"name": "message", "description": "Send plans, questions, tentative ideas, dead ends, or checked results to one available teammate or all available teammates. Label uncertainty and verification status. Delivery is immediate. Sending does not read incoming messages or wait for replies; use read_messages when notified.",
     "parameters": {"type": "object", "properties": {"to": {"type": "string", "description": "a teammate's name or all"}, "text": {"type": "string"}}, "required": ["to", "text"]}}},
    {"type": "function", "function": {"name": "read_messages", "description": "Read explicitly received unread peer messages.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "check_notifications", "description": "Check unread message counts by sender without reading messages.", "parameters": {"type": "object", "properties": {}}}},
]
TURN_TOOL = "<|im_end|>\n<|im_start|>user\n<tool_response>\n{res}\n</tool_response><|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
INLINE = "\n\n<tool_response>\n{res}\n</tool_response>\n\n"


def notice(counts):
    n = sum(counts.values())
    who = ", ".join(sorted(counts))
    return json.dumps({"unread_by_sender": dict(sorted(counts.items())), "notice": f"You have {n} unread message{'' if n == 1 else 's'} from {who}.\nUse read_messages to read them; this notification does not mark messages as read."})


class Board:
    """One team's message board: per-agent unread queues, wake events, quiescence detection."""
    def __init__(self, names):
        self.names = names
        self.unread = {n: [] for n in names}
        self.last_notified = {n: {} for n in names}   # counts as last shown to the agent
        self.wake = {n: asyncio.Event() for n in names}
        self.state = {n: "working" for n in names}    # working | idle | finished | spent
        self.log = []
        self.opened = set(); self.all_opened = asyncio.Event()   # opening round: who has taken (or skipped) their opening step

    def open_register(self, n):
        self.opened.add(n)
        if len(self.opened) >= len(self.names):
            self.all_opened.set()

    async def open_wait(self):
        try:
            await asyncio.wait_for(self.all_opened.wait(), 600)
        except asyncio.TimeoutError:
            pass

    def counts(self, n):
        c = {}
        for m in self.unread[n]:
            c[m["from"]] = c.get(m["from"], 0) + 1
        return c

    def pending(self, n):
        return self.counts(n) != self.last_notified[n]

    def send(self, frm, to, text, t):
        rcpts = [x for x in self.names if x != frm] if to is None else [to]
        for r in rcpts:
            self.unread[r].append({"from": frm, "text": text, "t": t})
            self.wake[r].set()
        self.log.append({"from": frm, "to": "all" if to is None else to, "text": text, "t": t})
        return rcpts

    def read(self, n):
        ms, self.unread[n] = self.unread[n][:MAX_READ], self.unread[n][MAX_READ:]
        self.last_notified[n] = self.counts(n)
        return ms

    def quiet(self):
        return all(self.state[n] in ("finished", "spent") or (self.state[n] == "idle" and not self.pending(n)) for n in self.names)


def parse_to(s, names, me):
    s = (s or "").strip().strip('"').lower()
    if s in ("all", "everyone", "team", "") or s == "all teammates":
        return None
    m = re.search(r"agent[_ ]?(\d+)", s)
    cand = f"agent_{m.group(1)}" if m else None
    return cand if cand in names and cand != me else "bad"


async def run_agent(args, tok, cl, board, names, me, problem, seed):
    comm = args.cond != "s3_nocomm"
    opening = args.cond.startswith("s3o_")      # first step = opening message to all, then a barrier, then free-form
    mates = [n for n in names if n != me]; random.Random(seed).shuffle(mates)
    task = TASK if comm else TASK[: TASK.index(" If you end a response")]
    head = {"s3": COLLAB + "\n\n" + task, "s3_coord": COLLAB + "\n\n" + task + " " + COORD, "s3_coord_min": task + " " + COORD_MIN, "s3_goal": TASK_GOAL, **{k: " ".join(x for x in (GOAL_CORE, v, OPEN_RULE, GOAL_TAIL) if x) for k, v in ENCOURAGE.items()}, "s3o_old": " ".join((OLD_TEAM, OLD_RULES, GOAL_TAIL)).replace("{n}", str(args.n)), "s3o_new": " ".join((NEW_TEAM, OPEN_RULE, GOAL_TAIL)).replace("{n}", str(args.n)), "s3o_coord": " ".join((COORD_TEAM, OPEN_RULE, GOAL_TAIL)).replace("{n}", str(args.n)), "s3o_who": " ".join((WHO_TEAM, OPEN_RULE, GOAL_TAIL)).replace("{n}", str(args.n)), "s3_nocomm": NOCOMM + "\n\n" + task}[args.cond]
    sysm = head + f"\n\nYou are {me}." + \
           f" Your generation allowance is {args.allowance} tokens; your context window is {args.maxlen} tokens, including observations." + \
           (("\n\n" + NOTIF_RULES + " " + IDLE_RULES) if comm else "")
    user = f"{problem}\n\n{SUFFIX}"
    msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": user}]
    render = lambda: tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False, **({"tools": TOOLS} if comm else {}))
    open_text, segs, transcript, events = "", [], [], []
    used = pieces = 0
    n_msg = n_read = n_check = n_notif = n_idle = n_bad = n_wake = 0
    finish, answer, carry = "spent", None, ""
    t0 = time.time()

    async def gen(prompt, max_tokens, stop):
        nonlocal pieces
        pieces += 1
        body = {"model": args.model, "prompt": prompt, "max_tokens": max_tokens, "temperature": 1.0, "top_p": 1.0, "top_k": -1, "seed": seed + 7919 * pieces,
                "stop": stop, "include_stop_str_in_output": True, "stream": False}
        for attempt in range(4):
            try:
                r = await cl.post("/completions", json=body)
                r.raise_for_status()
                c = r.json()["choices"][0]
                return c["text"], c["finish_reason"], c.get("stop_reason"), r.json()["usage"]["completion_tokens"]
            except Exception as e:
                err = e
                await asyncio.sleep(2 + 3 * attempt)
        raise RuntimeError(repr(err)[:200])

    first = opening
    while used < args.allowance:
        try:
            text, fin, stop_reason, ntok = await gen(render() + open_text + carry, min(args.open_tokens if first else args.piece, args.allowance - used), ["</tool_call>"])
        except Exception as e:
            board.open_register(me)
            finish = "error"; events.append({"type": "error", "err": str(e)}); break
        used += ntok
        was_first, first = first, False
        if was_first and not ("<tool_call>" in text and stop_reason == "</tool_call>"):
            board.open_register(me)          # no opening message: do not hold the team up; teammates' plans arrive as a notification
            events.append({"type": "no_opening", "t": used})
        if carry:
            text, carry = carry + text, ""
        if "<tool_call>" in text and stop_reason == "</tool_call>":
            k = text.index("<tool_call>")
            content, call = text[:k].rstrip(), text[k:]
            if content:
                segs.append(content)
            pc = parse_tool_call(call); name = None
            transcript.append({"role": "assistant", "content": content}); transcript.append({"role": "tool_call", "content": call})
            if pc is None or not comm:
                if was_first:
                    board.open_register(me)
                n_bad += 1
                res = "Unknown tool." if comm else "No tools are available."
                events.append({"type": "bad_tool", "t": used})
            else:
                name, a = pc
                if was_first and name != "message":
                    board.open_register(me); await board.open_wait()     # e.g. read_messages first: it then returns the teammates' plans
                if name == "message":
                    to = parse_to(a.get("to"), names, me)
                    txt = str(a.get("text", "")).strip()
                    if to == "bad" or not txt:
                        if was_first:
                            board.open_register(me)
                        res = "Delivery failed: unknown recipient; use a teammate's name or all." if to == "bad" else "Delivery failed: empty text."
                        n_bad += 1
                    else:
                        rc = board.send(me, to, txt, used); n_msg += 1
                        res = f"Delivered to {'all teammates' if to is None else to} ({len(rc)} recipient{'s' if len(rc) != 1 else ''}). Sending does not read incoming messages."
                        events.append({"type": "send", "t": used, "to": "all" if to is None else to, "text": txt, **({"opening": True} if was_first else {})})
                        if was_first:                                        # opening barrier: wait for everyone's plan, then show them with this result
                            board.open_register(me); await board.open_wait()
                            ms = board.read(me)
                            res += "\nOpening messages from your teammates:\n" + ("\n".join(f"[{m['from']}]: {m['text']}" for m in ms) if ms else "(none of your teammates sent an opening message)")
                            if args.cond in OPEN_AFTER:
                                res += "\n\n" + OPEN_AFTER[args.cond]
                            events.append({"type": "opening_read", "t": used, "n": len(ms), "from": [m["from"] for m in ms]})
                elif name == "read_messages":
                    ms = board.read(me); n_read += 1
                    res = ("\n".join(f"[{m['from']}]: {m['text']}" for m in ms) if ms else "(no unread messages)")
                    events.append({"type": "read", "t": used, "n": len(ms), "from": [m["from"] for m in ms]})
                else:
                    n_check += 1
                    c = board.counts(me); board.last_notified[me] = dict(c)
                    res = json.dumps({"unread_by_sender": c}) if c else json.dumps({"unread_by_sender": {}, "notice": "No unread messages."})
                    events.append({"type": "check", "t": used, "n": sum(c.values())})
            if comm and board.pending(me) and name != "read_messages":   # a notification rides along with the tool result
                c = board.counts(me); res += "\n" + notice(c); board.last_notified[me] = dict(c); n_notif += 1
            msgs.append({"role": "assistant", "content": open_text + content + "\n" + call}); msgs.append({"role": "tool", "content": res})
            transcript.append({"role": "tool", "content": res}); open_text = ""
            continue
        if fin == "length" and used < args.allowance:          # piece boundary: continue from the exact prefix, inject a notification if due
            if "<tool_call>" in text:                            # a tool call cut by the piece limit: let it finish before anything else
                k = text.index("<tool_call>")
                open_text += text[:k]; carry = text[k:]
                if text[:k].strip():
                    segs.append(text[:k])
                continue
            open_text += text
            segs.append(text)
            if comm and board.pending(me):   # notification "appended as a tool output": close the turn (prefix unchanged), tool turn, new assistant turn
                c = board.counts(me); board.last_notified[me] = dict(c); n_notif += 1
                msgs.append({"role": "assistant", "content": open_text.rstrip()}); msgs.append({"role": "tool", "content": notice(c)}); open_text = ""
                transcript.append({"role": "assistant", "content": text}); transcript.append({"role": "notification", "content": notice(c)})
                events.append({"type": "notify", "t": used, "n": sum(c.values())})
            continue
        # response ended (EOS) or allowance spent
        segs.append(text.rstrip()); transcript.append({"role": "assistant", "content": text.rstrip()})
        whole = open_text + text
        msgs.append({"role": "assistant", "content": whole.rstrip()}); open_text = ""
        if boxed(whole):
            finish, answer = "stop", boxed(whole); board.state[me] = "finished"
            break
        if used >= args.allowance:
            break
        # idle: wait for a message or quiescence
        n_idle += 1; board.state[me] = "idle"; events.append({"type": "idle", "t": used})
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
        if not board.pending(me):       # team is quiet: episode over for this agent
            finish = "idle"; break
        c = board.counts(me); board.last_notified[me] = dict(c); n_notif += 1; n_wake += 1
        msgs.append({"role": "tool", "content": notice(c)}); transcript.append({"role": "notification", "content": notice(c)})
        events.append({"type": "wake", "t": used, "n": sum(c.values())}); board.state[me] = "working"
    if board.state[me] not in ("finished",):
        # an agent that left on an error (e.g. its context overflowed) can never act again: mark it spent, otherwise its unread
        # messages keep the team from ever becoming quiet and idle teammates wait forever
        board.state[me] = "finished" if finish == "stop" else ("spent" if (used >= args.allowance or finish == "error") else "idle")
    for n in board.names:
        board.wake[n].set()          # let waiting teammates re-check quiescence now
    sol = "\n\n".join(s for s in segs if s)
    return {"msgs": msgs, "sol": sol, "answer": answer, "finish": finish, "used": used, "pieces": pieces, "segs": segs, "transcript": transcript, "events": events,
            "stats": {"n_msg": n_msg, "n_read": n_read, "n_check": n_check, "n_notif": n_notif, "n_idle": n_idle, "n_wake": n_wake, "n_bad": n_bad}, "name": me, "wall": time.time() - t0}


async def final_answer(args, tok, cl, st, seed):
    """Ask once for the final answer with the reserved allowance (no tools)."""
    msgs = st["msgs"] + [{"role": "user", "content": FINAL_USER}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    body = {"model": args.model, "prompt": prompt, "max_tokens": args.final_tokens, "temperature": 1.0, "top_p": 1.0, "top_k": -1, "seed": seed + 99991, "stream": False}
    try:
        r = await cl.post("/completions", json=body); r.raise_for_status()
        c = r.json()["choices"][0]
        st["final_text"], st["final_used"] = c["text"], r.json()["usage"]["completion_tokens"]
        st["answer"] = boxed(c["text"]); st["segs"].append(c["text"].rstrip())
        st["transcript"] += [{"role": "user", "content": FINAL_USER}, {"role": "assistant", "content": c["text"].rstrip()}]
        st["sol"] = "\n\n".join(s for s in st["segs"] if s)
    except Exception as e:
        st["final_text"], st["final_used"] = "", 0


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
    clients = [httpx.AsyncClient(base_url=u, timeout=httpx.Timeout(900, connect=60), limits=httpx.Limits(max_connections=1024, max_keepalive_connections=256)) for u in urls]
    sems = [asyncio.Semaphore(args.teams_inflight) for _ in urls]
    out, done, t0 = {}, [0], time.time()
    teams = [(p, t) for p in range(len(probs)) for t in range(args.teams)]
    N = args.n

    async def run_team(k, p, t):
        s = k % len(urls)
        async with sems[s]:
            rng = random.Random(args.seed * 1_000_003 + k)
            names = rng.sample(NAME_POOL, N)
            board = Board(names)
            res = await asyncio.gather(*(run_agent(args, tok, clients[s], board, names, me, probs[p], args.seed * 1_000_003 + 7919 * k + 13 * i) for i, me in enumerate(names)))
            await asyncio.gather(*(final_answer(args, tok, clients[s], st, args.seed * 1_000_003 + 7919 * k + 13 * i) for i, st in enumerate(res) if st["answer"] is None))
            for i, st in enumerate(res):
                out[(p, t, i)] = st
            out[(p, t, "log")] = board.log
            done[0] += 1
            if done[0] % 50 == 0 or done[0] == len(teams):
                ag = [v for kk, v in out.items() if kk[2] != "log"]
                print(f"[{args.cond}] {done[0]}/{len(teams)} teams in {time.time() - t0:.0f}s; msgs/agent={sum(a['stats']['n_msg'] for a in ag) / len(ag):.2f} reads/agent={sum(a['stats']['n_read'] for a in ag) / len(ag):.2f} "
                      f"finish: stop={sum(a['finish'] == 'stop' for a in ag) / len(ag):.2f} idle={sum(a['finish'] == 'idle' for a in ag) / len(ag):.2f} spent={sum(a['finish'] == 'spent' for a in ag) / len(ag):.2f} answered={sum(a['answer'] is not None for a in ag) / len(ag):.2f}", flush=True)
    await asyncio.gather(*(run_team(k, p, t) for k, (p, t) in enumerate(teams)))

    res = []
    for p, r in enumerate(rows):
        ag = [(p, t, i) for t in range(args.teams) for i in range(N)]
        res.append({"set": r["set"], "idx": r["idx"], "data_source": r["data_source"], "gt": r["gt"], "cond": args.cond, "teams": args.teams, "n": N, "problem": probs[p],
                    "msgs": [next((e["text"] for e in out[a]["events"] if e["type"] == "send"), None) for a in ag], "msgs1": [None] * len(ag), "r1_text": [""] * len(ag),
                    "r1_status": ["tool" if out[a]["stats"]["n_msg"] else "none" for a in ag], "r1_lens": [0] * len(ag),
                    "texts": [out[a]["sol"] for a in ag], "texts0": [None] * len(ag), "lens": [out[a]["used"] + out[a].get("final_used", 0) for a in ag],
                    "finish": [("length" if out[a]["finish"] == "spent" else out[a]["finish"]) for a in ag],
                    "s3": [{"name": out[a]["name"], "stats": out[a]["stats"], "events": out[a]["events"], "transcript": out[a]["transcript"], "finish": out[a]["finish"], "answer": out[a]["answer"],
                            "used": out[a]["used"], "final_used": out[a].get("final_used", 0), "pieces": out[a]["pieces"], "wall": out[a]["wall"]} for a in ag],
                    "s3_log": [out[(p, t, "log")] for t in range(args.teams)]})
    pickle.dump(res, open(args.out + ".tmp", "wb"))
    os.replace(args.out + ".tmp", args.out)
    print("saved", args.out, len(res), "problems x", args.teams, "teams of", N, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--model-path", required=True)
    ap.add_argument("--tokenizer", default=None)
    ap.add_argument("--urls", required=True)
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--cond", choices=["s3", "s3_nocomm", "s3_coord", "s3_coord_min", "s3_goal", "s3o_goal", "s3o_talk", "s3o_pair", "s3o_old", "s3o_new", "s3o_coord", "s3o_who"], default="s3")
    ap.add_argument("--teams", type=int, default=2)
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--out", required=True)
    ap.add_argument("--allowance", type=int, default=4096, help="work tokens per agent (paper: 8192)")
    ap.add_argument("--final-tokens", type=int, default=1024, help="reserved allowance for the final-answer request (paper: 1024)")
    ap.add_argument("--piece", type=int, default=1024, help="max tokens per generation request (paper: 1024)")
    ap.add_argument("--open-tokens", type=int, default=384, help="s3o_* only: budget for the opening message")
    ap.add_argument("--maxlen", type=int, default=16384)
    ap.add_argument("--teams-inflight", type=int, default=16)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    random.seed(a.seed)
    asyncio.run(run(a))
