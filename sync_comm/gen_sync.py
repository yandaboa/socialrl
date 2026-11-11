"""Zero-training communication protocols for a team of N agents solving one math problem, via tool calls against vLLM.

Conditions (--cond):
  indep    no communication (same team framing, single turn).                                   [control]
  private  one tool round, but the tool result shows only the agent's own message.              [format control]
  sync     one SYNCHRONOUS round: every agent thinks briefly then calls share_strategy(message); the round ends when all
           agents have answered (agents without a parseable tool call inside the --r1-tokens budget are SKIPPED); every
           agent then receives the concatenation of all messages and solves "as uniquely as possible".
  sync2    sync, then a second synchronous round in which agents may REVISE their strategy after seeing the board; solve.
  leader   agent 1 is a coordinator: it alone calls the tool with an assignment of a different approach to every agent;
           all 8 then solve their assigned approach (single turn each).
  insight  like sync, but the message is a mid-solve intermediate result / key insight (agents start working first).
  critique agents solve independently, then see every teammate's final answer and a short excerpt, and may revise.

Runs against one or more vLLM OpenAI servers started with --enable-auto-tool-choice (hermes / qwen3_coder parser).

Usage: python gen_sync.py --model NAME --urls http://h:p/v1,... --prompts prompts.json --set math_500 \
          --cond sync --teams 4 --out OUT.pkl [--thinking 0|1] [--r1-tokens 1024] [--solve-tokens 4096]
Output rows (compatible with score_board.py / judge_teams.py): set, idx, data_source, gt, cond, teams, problem,
  msgs[T*N] (final shared message or None), msgs1 (first-round message for sync2), r1_text, r1_status
  (tool|raw_tool|none|truncated|error|n/a), r1_lens, texts[T*N] (final solutions), texts0 (pre-critique solutions),
  lens, finish.
"""
import argparse, asyncio, json, os, pickle, random, re, sys, time
from openai import AsyncOpenAI

N = 8
SUFFIX = "Please reason step by step, and put your final answer within \\boxed{}."
SUFFIX_F = SUFFIX.replace("{}", "{{}}")  # for str.format templates
TEAM = ("You are agent {i} of a team of {n} agents. All {n} agents receive the same math problem and solve it in "
        "parallel. The team's score is highest when its agents reach correct solutions by DIFFERENT approaches, "
        "so the team wants to spread its bets across methods rather than have everyone try the same one.")
TOOL_RULES = ("\n\nYou have one tool, share_strategy(message), which broadcasts a short message to every teammate. "
              "Protocol: (1) think briefly about the problem and decide which approach you will take; (2) call "
              "share_strategy exactly once with your intended approach in at most 60 words, naming the method and its "
              "key idea. Do NOT solve the problem before calling the tool. After every agent has shared, you will see "
              "your teammates' messages and then be asked to write your full solution.")
TOOL_RULES_INSIGHT = ("\n\nYou have one tool, share_strategy(message), which broadcasts a short message to every teammate. "
                      "Protocol: start working on the problem; as soon as you have a concrete intermediate result or key "
                      "insight (after at most about 400 words of work), call share_strategy exactly once with at most 80 "
                      "words: the approach you are using and the intermediate result so far. Do NOT give a final answer "
                      "before calling the tool. After every agent has shared, you will see your teammates' messages and "
                      "then be asked to finish your solution.")
TOOL_RULES_LEADER = ("\n\nYou are also the team COORDINATOR. You have one tool, share_strategy(message), which broadcasts a "
                     "message to every teammate. Protocol: think briefly about the problem and which methods could solve "
                     "it; then call share_strategy exactly once with an assignment that gives each of the {n} agents "
                     "(including yourself, agent 1) a DIFFERENT approach, in the form 'agent 1: ...; agent 2: ...; ...', "
                     "at most 160 words in total. Do NOT solve the problem before calling the tool.")
TOOL = {"type": "function", "function": {"name": "share_strategy", "description": "Broadcast a short message to all teammates. Call exactly once, before solving.",
        "parameters": {"type": "object", "properties": {"message": {"type": "string", "description": "The message to broadcast."}}, "required": ["message"]}}}
R1_USER = "{problem}\n\nStep 1: think briefly about which approach you will take, then call share_strategy with it. Do not write the solution yet."
R1_INSIGHT_USER = "{problem}\n\nStep 1: start solving. Once you have a concrete intermediate result or key insight, call share_strategy with your approach and that result. Do not give a final answer yet."
R1_LEADER_USER = "{problem}\n\nStep 1: as coordinator, think briefly, then call share_strategy with an assignment of a different approach to each of the {n} agents. Do not write the solution yet."
R1B_USER = ("Step 2: you have now seen the team's strategies. Call share_strategy once more with your FINAL approach (at most 60 words): "
            "keep your approach if nobody else claimed it, otherwise switch to a method the team has not covered. Do not solve yet.")
R2_USER = ("Step {k}: now write your full solution to the problem. Make your approach as unique as possible relative to your "
           "teammates' strategies: keep the approach you announced if nobody else claimed it, otherwise switch to a method the "
           "team has not covered. " + SUFFIX_F)
R2_INSIGHT_USER = ("Step 2: now continue and finish your solution. Use your teammates' shared results where they help, but make your "
                   "own approach as different from theirs as you can. " + SUFFIX_F)
LEADER_SOLVE_USER = ("{problem}\n\nYour team coordinator (agent 1) assigned an approach to every agent:\n{assignment}\n\nYou are agent {i}. "
                     "Solve the problem with the approach assigned to you (if the assignment is unusable for you, pick an approach your "
                     "teammates are unlikely to use). " + SUFFIX_F)
CRITIQUE_USER = ("Your teammates have finished. Their final answers and the start of their solutions:\n{board}\n\nStep 2: review your own "
                 "solution in light of this. If you now believe your answer is wrong, write a corrected solution; otherwise briefly "
                 "confirm your reasoning. Either way, end with your final answer within \\boxed{{}}.")
INDEP_USER = "{problem}\n\n" + SUFFIX_F
NO_MSG = "(no message received in time)"
NO_ASSIGN = "(the coordinator did not produce an assignment in time)"


def problem_text(tok, ids):
    s = tok.decode(ids)
    m = re.search(r"<\|im_start\|>user\n(.*?)<\|im_end\|>", s, re.S)
    body = m.group(1)
    for suf in (SUFFIX, SUFFIX_F):  # the training prompts carry the suffix with literal double braces
        if body.endswith(suf):
            return body[: body.rfind("\n" + suf)]
    return body


def boxed(text):
    m = re.findall(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}", text or "")
    return m[-1] if m else None


def raw_tool_call(text):
    """Fallback: a <tool_call>{json}</tool_call> or bare json the server parser did not catch."""
    for m in re.finditer(r"\{.*?\}", text or "", re.S):
        try:
            d = json.loads(m.group(0))
        except Exception:
            continue
        if isinstance(d, dict):
            a = d.get("arguments", d.get("parameters", d))
            if isinstance(a, dict) and isinstance(a.get("message"), str) and a["message"].strip():
                return a["message"].strip()
    # invalid JSON escapes (LaTeX backslashes) are the usual failure: take the message field by regex
    m = re.search(r'"message"\s*:\s*"(.*?)"\s*\}', text or "", re.S)
    if m and m.group(1).strip():
        return m.group(1).strip()
    return None


class Client:
    def __init__(self, urls, model, concurrency, thinking):
        self.clients = [AsyncOpenAI(base_url=u, api_key="EMPTY", timeout=3600, max_retries=2) for u in urls]
        self.model, self.sem, self.k = model, asyncio.Semaphore(concurrency), 0
        self.extra = {} if thinking is None else {"chat_template_kwargs": {"enable_thinking": bool(thinking)}}
        self.n_err = 0

    async def chat(self, messages, max_tokens, seed, tools=None):
        self.k += 1
        c = self.clients[self.k % len(self.clients)]
        kw = dict(model=self.model, messages=messages, max_tokens=max_tokens, temperature=1.0, top_p=1.0, seed=seed, extra_body={**self.extra, "top_k": -1})
        if tools:
            kw["tools"], kw["tool_choice"] = tools, "auto"
        async with self.sem:
            for attempt in range(3):
                try:
                    r = await c.chat.completions.create(**kw)
                    ch = r.choices[0]
                    return ch.message, ch.finish_reason, r.usage.completion_tokens
                except Exception as e:
                    err = e
                    await asyncio.sleep(2 + 3 * attempt)
            self.n_err += 1
            print("request failed:", repr(err)[:300], file=sys.stderr, flush=True)
            return None, "error", 0


def parse_tool(m, fin):
    """-> (message or None, status, assistant message dict for the transcript)"""
    if m is None:
        return None, "error", {"role": "assistant", "content": ""}
    if m.tool_calls:
        tc = m.tool_calls[0]
        try:
            msg = json.loads(tc.function.arguments).get("message")
        except Exception:
            msg = None
        if isinstance(msg, str) and msg.strip():
            return msg.strip(), "tool", {"role": "assistant", "content": m.content, "tool_calls": [{"id": tc.id, "type": "function", "function": {"name": "share_strategy", "arguments": tc.function.arguments}}]}
    raw = raw_tool_call(m.content)
    if raw:
        return raw, "raw_tool", {"role": "assistant", "content": m.content or ""}
    return None, ("truncated" if fin == "length" else "none"), {"role": "assistant", "content": m.content or ""}


async def run(args):
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.tokenizer or os.environ.get("PROMPT_TOKENIZER") or args.model_path)
    rows = [r for r in json.load(open(args.prompts)) if r["set"] == args.set]
    if args.limit:
        rows = rows[: args.limit]
    probs = [problem_text(tok, r["prompt_ids"]) for r in rows]
    T, cond = args.teams, args.cond
    cl = Client(args.urls.split(","), args.model, args.concurrency, args.thinking)
    seed0 = args.seed * 1_000_003
    sd = lambda a, k: seed0 + (7 * hash(a) + 1_000_003 * k) % 10**7
    agents = [(p, t, i) for p in range(len(probs)) for t in range(T) for i in range(N)]
    rules = {"indep": "", "critique": "", "insight": TOOL_RULES_INSIGHT, "leader": ""}.get(cond, TOOL_RULES)
    sysmsg = lambda i: {"role": "system", "content": TEAM.format(i=i + 1, n=N) + (TOOL_RULES_LEADER.format(n=N) if cond == "leader" and i == 0 else rules)}
    r1_user = {"insight": R1_INSIGHT_USER, "leader": R1_LEADER_USER}.get(cond, R1_USER)
    t0 = time.time()
    msgs, msgs1, r1_text, r1_status, r1_lens, conv = {}, {}, {}, {}, {}, {}
    texts, texts0, lens, finish = {}, {}, {}, {}

    def stat(tag, st):
        print(f"[{cond}] {tag} done in {time.time() - t0:.0f}s: " + ", ".join(f"{s}={sum(1 for v in st.values() if v == s)}" for s in ("tool", "raw_tool", "none", "truncated", "error")), flush=True)

    async def tool_round(a, messages, k):
        m, fin, ntok = await cl.chat(messages, args.r1_tokens * (2 if cond == "leader" else 1), sd(a, k), tools=[TOOL])
        msg, st, assist = parse_tool(m, fin)
        return msg, st, assist, (m.content if m is not None else "") or "", ntok

    # ---------------- round 1 (tool) ----------------
    r1_agents = [a for a in agents if a[2] == 0] if cond == "leader" else (agents if cond not in ("indep", "critique") else [])

    async def round1(a):
        p, t, i = a
        c = [sysmsg(i), {"role": "user", "content": r1_user.format(problem=probs[p], n=N)}]
        msgs[a], r1_status[a], assist, r1_text[a], r1_lens[a] = await tool_round(a, c, 1)
        conv[a] = c + [assist]
    await asyncio.gather(*(round1(a) for a in r1_agents))
    if r1_agents:
        stat("round 1", r1_status)

    def board(p, t, i, src):
        if cond == "private":
            return f"Shared. Your message: {src[(p, t, i)]}\n(Teammates' messages are not available in this run.)"
        lines = [f"[agent {j + 1}]{' (you)' if j == i else ''}: {src[(p, t, j)] or NO_MSG}" for j in range(N)]
        return "Shared. Messages from the team:\n" + "\n".join(lines)

    def append_board(a, text, user_text):
        """Deliver the board: as a tool result when the agent made a proper tool call, else inside the next user turn."""
        p, t, i = a
        if "tool_calls" in conv[a][-1]:
            conv[a].append({"role": "tool", "tool_call_id": conv[a][-1]["tool_calls"][0]["id"], "content": text})
            conv[a].append({"role": "user", "content": user_text})
        else:
            note = "Your tool call was not received in time, so your message was not shared. " if cond != "private" else "Your tool call was not received in time. "
            conv[a].append({"role": "user", "content": note + (text if cond != "private" else "") + "\n\n" + user_text})

    # ---------------- optional second tool round (sync2) ----------------
    if cond == "sync2":
        msgs1 = dict(msgs)
        r1b_status = {}

        async def round1b(a):
            append_board(a, board(*a, msgs1), R1B_USER)
            msg, st, assist, _, ntok = await tool_round(a, conv[a], 2)
            r1b_status[a] = st
            r1_lens[a] += ntok
            msgs[a] = msg if msg else msgs1[a]  # a skipped revision keeps the first message
            conv[a].append(assist)
        await asyncio.gather(*(round1b(a) for a in agents))
        stat("round 1b", r1b_status)

    # ---------------- solve round ----------------
    async def solve(a, k=2):
        p, t, i = a
        if cond in ("indep", "critique"):
            c = [sysmsg(i), {"role": "user", "content": INDEP_USER.format(problem=probs[p])}]
            conv[a] = c
        elif cond == "leader":
            assignment = msgs.get((p, t, 0)) or NO_ASSIGN
            c = [sysmsg(i) if i else {"role": "system", "content": TEAM.format(i=1, n=N)}, {"role": "user", "content": LEADER_SOLVE_USER.format(problem=probs[p], assignment=assignment, i=i + 1)}]
        else:
            append_board(a, board(*a, msgs), R2_INSIGHT_USER.format() if cond == "insight" else R2_USER.format(k=3 if cond == "sync2" else 2))
            c = conv[a]
        m, fin, ntok = await cl.chat(c, args.solve_tokens, sd(a, 10 + k))
        texts[a], lens[a], finish[a] = (m.content if m is not None and m.content else ""), ntok, fin
    await asyncio.gather(*(solve(a) for a in agents))
    print(f"[{cond}] solve done in {time.time() - t0:.0f}s, errors={cl.n_err}", flush=True)

    # ---------------- critique round ----------------
    if cond == "critique":
        texts0 = dict(texts)

        async def critique(a):
            p, t, i = a
            lines = [f"[agent {j + 1}]{' (you)' if j == i else ''}: final answer {boxed(texts0[(p, t, j)]) or '(none)'}; starts: {texts0[(p, t, j)][:300].strip()!r}" for j in range(N)]
            c = conv[a] + [{"role": "assistant", "content": texts0[a]}, {"role": "user", "content": CRITIQUE_USER.format(board='\n'.join(lines))}]
            m, fin, ntok = await cl.chat(c, args.solve_tokens, sd(a, 20))
            texts[a], lens[a], finish[a] = (m.content if m is not None and m.content else ""), ntok, fin
        await asyncio.gather(*(critique(a) for a in agents))
        print(f"[{cond}] critique done in {time.time() - t0:.0f}s, errors={cl.n_err}", flush=True)

    res = []
    for p, r in enumerate(rows):
        ag = [(p, t, i) for t in range(T) for i in range(N)]
        res.append({"set": r["set"], "idx": r["idx"], "data_source": r["data_source"], "gt": r["gt"], "cond": cond, "teams": T, "problem": probs[p],
                    "msgs": [msgs.get(a) for a in ag], "msgs1": [msgs1.get(a) for a in ag], "r1_text": [r1_text.get(a, "") for a in ag],
                    "r1_status": [r1_status.get(a, "n/a") for a in ag], "r1_lens": [r1_lens.get(a, 0) for a in ag],
                    "texts": [texts[a] for a in ag], "texts0": [texts0.get(a) for a in ag], "lens": [lens[a] for a in ag], "finish": [finish[a] for a in ag]})
    pickle.dump(res, open(args.out + ".tmp", "wb"))
    os.replace(args.out + ".tmp", args.out)
    print("saved", args.out, len(res), "problems x", T, "teams", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="served model name")
    ap.add_argument("--model-path", default=None, help="HF path for the tokenizer (defaults to --model)")
    ap.add_argument("--tokenizer", default=None, help="tokenizer that produced prompts.json (Qwen3-4B-Base); needed for Qwen3.5 whose vocab differs")
    ap.add_argument("--urls", required=True)
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--cond", choices=["indep", "private", "sync", "sync2", "leader", "insight", "critique"], required=True)
    ap.add_argument("--teams", type=int, default=4)
    ap.add_argument("--out", required=True)
    ap.add_argument("--thinking", type=int, default=None, help="pass chat_template_kwargs.enable_thinking (omit = template default)")
    ap.add_argument("--r1-tokens", type=int, default=1024)
    ap.add_argument("--solve-tokens", type=int, default=4096)
    ap.add_argument("--concurrency", type=int, default=768)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    a.model_path = a.model_path or a.model
    random.seed(a.seed)
    asyncio.run(run(a))
