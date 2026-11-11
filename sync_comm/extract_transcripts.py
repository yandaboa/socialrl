"""Extract real transcripts for the write-up: (a) selected teams across models, (b) the exact conversation each
protocol presents to an agent, rendered from the gen_sync templates with the model's real outputs filled in.
Usage: python extract_transcripts.py OUT_JSON   (run on the node; pickles under out/ and out_vm/)"""
import glob, json, os, pickle, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_sync as g

N = 8
DIRS = ["/root/work/sync_comm/out_vm", "/root/work/sync_comm/out"]


def load(tag, es, cond):
    for d in DIRS:
        f = f"{d}/{tag}__{es}__{cond}.pkl"
        if os.path.exists(f):
            data = pickle.load(open(f, "rb"))
            sc = {x["idx"]: x for x in json.load(open(f.replace(".pkl", ".scores.json")))} if os.path.exists(f.replace(".pkl", ".scores.json")) else {}
            return data, sc
    return None, None


def team(tag, es, cond, idx, t):
    data, sc = load(tag, es, cond)
    r = next(x for x in data if x["idx"] == idx)
    sl = slice(t * N, (t + 1) * N)
    return {"tag": tag, "set": es, "cond": cond, "idx": idx, "team": t, "problem": r["problem"], "gt": r["gt"],
            "msgs": r["msgs"][sl], "msgs1": (r.get("msgs1") or [None] * len(r["msgs"]))[sl], "r1_status": r["r1_status"][sl], "r1_text": r["r1_text"][sl],
            "texts": r["texts"][sl], "texts0": (r.get("texts0") or [None] * len(r["texts"]))[sl], "finish": r["finish"][sl],
            "correct": sc[idx]["correct"][sl] if sc else None, "answers": [g.boxed(s) for s in r["texts"][sl]]}


def sysmsg(cond, i):
    rules = {"indep": "", "critique": "", "insight": g.TOOL_RULES_INSIGHT, "leader": ""}.get(cond, g.TOOL_RULES)
    return g.TEAM.format(i=i + 1, n=N) + (g.TOOL_RULES_LEADER.format(n=N) if cond == "leader" and i == 0 else rules)


def board(cond, i, msgs):
    if cond == "private":
        return f"Shared. Your message: {msgs[i]}\n(Teammates' messages are not available in this run.)"
    lines = [f"[agent {j + 1}]{' (you)' if j == i else ''}: {msgs[j] or g.NO_MSG}" for j in range(N)]
    return "Shared. Messages from the team:\n" + "\n".join(lines)


def render(tm, i):
    """Conversation as agent i saw it, as a list of (role, text)."""
    cond, p = tm["cond"], tm["problem"]
    tc = lambda m: f'<tool_call>\n{{"name": "share_strategy", "arguments": {{"message": {json.dumps(m)}}}}}\n</tool_call>'
    conv = [("system", sysmsg(cond, i))]
    if cond == "indep":
        conv += [("user", g.INDEP_USER.format(problem=p)), ("assistant (solution)", tm["texts"][i])]
    elif cond == "critique":
        conv += [("user", g.INDEP_USER.format(problem=p)), ("assistant (first solution)", tm["texts0"][i])]
        lines = [f"[agent {j + 1}]{' (you)' if j == i else ''}: final answer {g.boxed(tm['texts0'][j]) or '(none)'}; starts: {tm['texts0'][j][:300].strip()!r}" for j in range(N)]
        conv += [("user", g.CRITIQUE_USER.format(board="\n".join(lines))), ("assistant (revision)", tm["texts"][i])]
    elif cond == "leader":
        if i == 0:
            conv += [("user", g.R1_LEADER_USER.format(problem=p, n=N)), ("assistant (tool call)", tc(tm["msgs"][0]) if tm["msgs"][0] else tm["r1_text"][0])]
            conv += [("-- new single-turn conversation for the solve --", "")]
        assignment = tm["msgs"][0] or g.NO_ASSIGN
        conv += [("system", g.TEAM.format(i=i + 1, n=N)), ("user", g.LEADER_SOLVE_USER.format(problem=p, assignment=assignment, i=i + 1)), ("assistant (solution)", tm["texts"][i])]
    else:
        r1 = {"insight": g.R1_INSIGHT_USER}.get(cond, g.R1_USER)
        conv += [("user", r1.format(problem=p, n=N))]
        src = tm["msgs1"] if cond == "sync2" else tm["msgs"]
        if tm["r1_status"][i] in ("tool", "raw_tool"):
            conv += [("assistant (tool call)", tc(src[i] if src[i] else tm["msgs"][i]))]
            if cond == "sync2":
                conv += [("tool result", board(cond, i, src)), ("user", g.R1B_USER), ("assistant (tool call, revised)", tc(tm["msgs"][i]))]
            conv += [("tool result", board(cond, i, tm["msgs"])), ("user", g.R2_INSIGHT_USER.format() if cond == "insight" else g.R2_USER.format(k=3 if cond == "sync2" else 2))]
        else:
            conv += [("assistant (no valid tool call)", tm["r1_text"][i]), ("user", "Your tool call was not received in time, so your message was not shared. " + board(cond, i, tm["msgs"]) + "\n\n" + g.R2_USER.format(k=2))]
        conv += [("assistant (solution)", tm["texts"][i])]
    return [{"role": r, "text": t} for r, t in conv]


out = {"examples": [], "protocols": {}}
# (a) head-to-head teams: same problem and team index across models
for tag in ["qwen3_4b", "qwen3p5_4b", "qwen3p5_4b_base_nt"]:
    for idx, t in [(197, 0), (455, 3 if tag != "qwen3p5_4b_base_nt" else 1), (388, 0)]:
        try:
            out["examples"].append(team(tag, "math_500", "sync", idx, t))
        except Exception as e:
            print("skip", tag, idx, t, e)
out["examples"].append(team("qwen3_4b", "aime25", "sync", 12, 2))
out["examples"].append(team("qwen3p5_4b", "aime25", "sync", 28, 3))
out["examples"].append(team("qwen3_4b_base", "math_500", "sync", 197, 0))
out["examples"].append(team("polyepo_500", "math_500", "sync", 197, 0))
# (b) protocol renders: Qwen3.5-4B on AIME25 problem 0 (short problem), team 0, agent 2 (index 1); leader shows agent 1 too
for cond in ["indep", "private", "sync", "sync2", "leader", "insight", "critique"]:
    tm = team("qwen3p5_4b", "aime25", cond, 0, 0)
    out["protocols"][cond] = {"team": tm, "agent": 1, "conv": render(tm, 1)} | ({"leader_conv": render(tm, 0)} if cond == "leader" else {})
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print("wrote", sys.argv[1], len(out["examples"]), "examples")
