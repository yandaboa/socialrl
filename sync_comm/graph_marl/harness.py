"""Synchronous team rollout harness for the maze environments (graph_env.py).

A team of N agents runs in lock-step rounds: in every round each active agent generates one turn (one tool call), then the
environment applies the calls in agent order and each agent gets its tool result. Agents explore their own copy of the same
maze, so without communication they are independent given the maze; with communication (comm=True) a message sent in round r
is readable from round r + 1 on, which keeps rollouts deterministic given the samples.

The harness is model-agnostic: `gen(key, prompt_ids, max_tokens)` -> (token_ids, logprobs) is supplied by the caller (the verl
agent loop, or eval_standalone.py for a plain vLLM server). It builds the exact token sequence of every agent together with
a mask of which tokens the policy generated, which is what the trainer needs.

Tools (Qwen3 chat-template tool calls): look(), move(room_id), submit_answer(answer) [math mazes], message(agent_id, text) and
read_messages() [comm=True]."""
import asyncio
import json
import os
import re

from graph_env import Maze, Walker, team_metrics

T_LOOK = {"type": "function", "function": {"name": "look", "description": "Observe the current room and the adjacent rooms. Does not use a move.", "parameters": {"type": "object", "properties": {}}}}
T_MOVE = {"type": "function", "function": {"name": "move", "description": "Move to an adjacent room. Uses one move.",
                                           "parameters": {"type": "object", "properties": {"room_id": {"type": "string", "description": "number of an adjacent room"}}, "required": ["room_id"]}}}
T_SUBMIT = {"type": "function", "function": {"name": "submit_answer", "description": "Answer the challenge on the locked door in the current room. A wrong answer costs one move.",
                                             "parameters": {"type": "object", "properties": {"answer": {"type": "string", "description": "the integer result"}}, "required": ["answer"]}}}
T_MSG = {"type": "function", "function": {"name": "message", "description": "Send a message to one teammate (\"agent_2\") or to all teammates (\"all\"). Does not use a move.",
                                          "parameters": {"type": "object", "properties": {"agent_id": {"type": "string"}, "text": {"type": "string"}}, "required": ["agent_id", "text"]}}}
T_READ = {"type": "function", "function": {"name": "read_messages", "description": "Read the messages teammates have sent you. Does not use a move.", "parameters": {"type": "object", "properties": {}}}}


def tools_for(maze, comm):
    return [T_LOOK, T_MOVE] + ([T_SUBMIT] if maze.math else []) + ([T_MSG, T_READ] if comm else [])


def system_prompt(k, N, maze, comm):
    """Same text for every objective: it states the facts of the task and nothing about how the team is scored."""
    s = (f"You are agent_{k + 1} in a team of {N} agents (agent_1 to agent_{N}) exploring a maze. Every agent starts in the same start room, each in its own copy of "
         f"the same maze: the rooms, the room numbers and the exits are identical for all agents, but you cannot see the other agents"
         + (", and messages are the only way to reach them. " if comm else ". ")
         + "The maze is a tree: corridors lead from the start room through junctions to dead ends, and some dead ends are exits. You cannot tell whether a dead end is "
         f"an exit until you are in it. You have {maze.budget_moves} moves; each move takes you to one adjacent room and returns the description of that room, so you do not need "
         "to look before every move. Your goal is to reach an exit before you run out of moves. ")
    if maze.math:
        s += ("Some corridor rooms have a locked door with an arithmetic challenge: you must answer it correctly with submit_answer before you can go deeper, and "
              "every wrong answer costs one move. You may work the calculation out briefly before calling the tool. ")
    return s + "Act by calling exactly one tool per turn."


_CALL = re.compile(r"<tool_call>\s*(\{.*?\})\s*(?:</tool_call>|$)", re.S)
LENIENT = os.environ.get("GRAPH_PARSE", "lenient") != "strict"


def parse_action(text, lenient=None):
    """(name, args) of the first tool call in a generated turn, or None.
    strict: the JSON object must be followed directly by </tool_call> (or the end of the turn).
    lenient (default): the first JSON object after <tool_call> counts, whatever follows it. Under RL the policy sometimes emits a few stray
    tokens between the JSON and the closing tag; the strict parser turns each of those into an invalid action."""
    lenient = LENIENT if lenient is None else lenient
    try:
        if lenient:
            i = text.find("<tool_call>")
            i = text.find("{", i if i >= 0 else 0) if i >= 0 else -1
            if i < 0:
                return None
            j, _ = json.JSONDecoder().raw_decode(text[i:])
        else:
            m = _CALL.search(text)
            if not m:
                return None
            j = json.loads(m.group(1))
        name, args = j.get("name"), j.get("arguments") or {}
        if isinstance(args, str):
            args = json.loads(args)
        return (str(name), args) if isinstance(args, dict) and name else None
    except Exception:
        return None


class Board:
    """Round-synchronous message board: messages posted in a round are delivered at the end of that round."""

    def __init__(self, N):
        self.N, self.inbox, self.pending, self.log = N, [[] for _ in range(N)], [], []

    def post(self, k, to, text, rnd):
        to = str(to).strip().lower()
        tgt = [j for j in range(self.N) if j != k] if to in ("all", "everyone", "team", "") else [j for j in range(self.N) if to in (f"agent_{j + 1}", str(j + 1)) and j != k]
        if not tgt:
            return f"Unknown recipient {to!r}. Use \"all\" or agent_1 .. agent_{self.N}."
        self.pending += [(j, f"agent_{k + 1}: {text}") for j in tgt]
        self.log.append(dict(round=rnd, frm=k, to=to, text=text))
        return f"Message sent to {'all teammates' if len(tgt) > 1 else f'agent_{tgt[0] + 1}'}."

    def flush(self):
        for j, m in self.pending:
            self.inbox[j].append(m)
        self.pending = []

    def read(self, k):
        ms, self.inbox[k] = self.inbox[k], []
        return "\n".join(ms) if ms else "No new messages."


async def run_team(tok, gen, spec, N=4, key="t", think=False, comm=False, resp_cap=2048, strategy="terminal"):
    """Roll out one team on Maze(spec). Returns dict(maze, agents=[...], team=team_metrics, board log).
    Each agent dict: prompt_ids, seq (full token ids), mask (1 = generated by the policy), lps (logprob per generated token),
    transcript (role/content list for reading), plus the Walker summary."""
    maze = Maze(spec)
    s = maze.spec
    tools, board = tools_for(maze, comm), Board(N)
    think_pre = "" if think else "<think>\n\n</think>\n\n"
    eot = tok.encode("<|im_end|>", add_special_tokens=False)
    A = []
    for k in range(N):
        w = Walker(maze)
        first = maze.describe(w)
        msgs = [{"role": "system", "content": system_prompt(k, N, maze, comm)}, {"role": "user", "content": first}]
        pids = tok.apply_chat_template(msgs, tools=tools, add_generation_prompt=True, tokenize=True, enable_thinking=think)
        pids = list(pids["input_ids"] if isinstance(pids, dict) or hasattr(pids, "keys") else pids)
        A.append(dict(w=w, seq=list(pids), mask=[0] * len(pids), lps=[], prompt_len=len(pids), used=0, turns=0, n_msg=0, n_read=0, n_look=0, bad=0, last=None,
                      transcript=[{"role": "system", "content": msgs[0]["content"]}, {"role": "user", "content": first}], stop=None))
    rnd = 0
    while True:
        live = [k for k, a in enumerate(A) if not a["w"].done and a["stop"] is None]
        if not live:
            break
        for k in live:      # budgets: turns, generated tokens, context
            a = A[k]
            if a["turns"] >= maze.budget_turns:
                a["stop"] = "turns"
            elif a["used"] >= int(s["tokens"]):
                a["stop"] = "tokens"
            elif len(a["seq"]) - a["prompt_len"] > resp_cap - int(s["turn_tokens"]) - 160:
                a["stop"] = "context"
        live = [k for k in live if A[k]["stop"] is None]
        if not live:
            break
        outs = await asyncio.gather(*(gen(f"{key}-a{k}", A[k]["seq"], min(int(s["turn_tokens"]), int(s["tokens"]) - A[k]["used"])) for k in live))
        for k, (tids, lps) in zip(live, outs):
            a, w = A[k], A[k]["w"]
            tids = list(tids)
            if tids and tids[-1] == eot[0]:        # the turn terminator is added below as an injected token, never trained on twice
                tids, lps = tids[:-1], list(lps)[:-1]
            text = tok.decode(tids, skip_special_tokens=False)
            a["seq"] += tids; a["mask"] += [1] * len(tids); a["lps"] += list(lps)[:len(tids)] + [0.0] * (len(tids) - len(lps)); a["used"] += len(tids); a["turns"] += 1
            a["transcript"].append({"role": "assistant", "content": text})
            act = parse_action(text.split("</think>")[-1])
            if act is None:
                a["bad"] += 1; w.invalid += 1
                obs = "Invalid action: call exactly one tool, as a JSON object inside <tool_call></tool_call>. " + maze.describe(w)
            elif act[0] == "message" and comm:
                a["n_msg"] += 1
                obs = board.post(k, act[1].get("agent_id", "all"), str(act[1].get("text", ""))[:400], rnd)
            elif act[0] == "read_messages" and comm:
                a["n_read"] += 1
                obs = board.read(k)
            elif act[0] == "look" and a["last"] == "look":        # looking again changes nothing: say so instead of repeating the description
                a["n_look"] += 1
                obs = "Nothing has changed since your last look. Choose an adjacent room and call move."
            else:
                a["n_look"] += act[0] == "look"
                obs = maze.act(w, act[0], act[1])
            a["last"] = act[0] if act else None
            a["obs"] = obs
        board.flush()
        for k in live:      # tool results (with an unread-message notice when communication is on)
            a = A[k]
            obs = a.pop("obs")
            if comm and board.inbox[k] and not a["w"].done:
                obs += f" You have {len(board.inbox[k])} unread message{'s' if len(board.inbox[k]) > 1 else ''}."
            a["transcript"].append({"role": "tool", "content": obs})
            inj = tok.encode(f"<|im_end|>\n<|im_start|>user\n<tool_response>\n{obs}\n</tool_response><|im_end|>\n" + ("" if a["w"].done else f"<|im_start|>assistant\n{think_pre}"), add_special_tokens=False)
            a["seq"] += inj; a["mask"] += [0] * len(inj)
        rnd += 1
    agents = []
    for k, a in enumerate(A):
        w = a.pop("w")
        if w.end is None:
            w.end = a["stop"] or "stopped"
        agents.append({**w.summary(maze), "k": k, "gen_tokens": a["used"], "turns": a["turns"], "bad_calls": a["bad"], "n_msg": a["n_msg"], "n_read": a["n_read"], "n_look": a["n_look"],
                       "seq": a["seq"], "mask": a["mask"], "lps": a["lps"], "prompt_len": a["prompt_len"], "transcript": a["transcript"]})
    tm = team_metrics(maze, agents, strategy)
    tm.update(rounds=rnd, gen_tokens=sum(a["gen_tokens"] for a in agents) / N, turns=sum(a["turns"] for a in agents) / N, bad_calls=sum(a["bad_calls"] for a in agents) / N,
              n_msg=sum(a["n_msg"] for a in agents) / N, n_look=sum(a["n_look"] for a in agents) / N,
              gates_solved=sum(len(a["solved"]) for a in agents) / N, gates_wrong=sum(len(a["wrong"]) for a in agents) / N)
    return dict(maze=maze, agents=agents, team=tm, messages=board.log)
