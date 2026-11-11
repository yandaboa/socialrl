"""Qualitative audit of sync-comm teams by the external DeepSeek endpoint (OpenRelay), written to Markdown.

For each sampled team the model sees: problem, ground truth, every agent's round-1 status and shared message,
every agent's solution (truncated) with its correctness, and returns a structured JSON judgement of the
communication (meaningful? duplicated? did anyone coordinate / switch because of teammates? did solutions
follow the announced strategy? copying or degenerate behaviour? anomalies?).

Usage: python audit_teams.py OUT_MD PKL[:SCORES_JSON] ... [--teams-per-set 6] [--seed 0]
Env: OPENRELAY_API_KEY (or JUDGE_API_KEY); optional AUDIT_MODEL, AUDIT_BASE_URL, AUDIT_CONCURRENCY.
Writes OUT_MD and OUT_MD.jsonl (one judged team per line).
"""
import argparse, asyncio, collections, json, os, pickle, random, re, sys, time
from openai import AsyncOpenAI

N = 8
BASE_URL = os.environ.get("AUDIT_BASE_URL", "https://inference.openrelay.inc/v1")
MODEL = os.environ.get("AUDIT_MODEL", "openrelay/deepseek-v4.1-flash-abliterated")
KEY = os.environ.get("JUDGE_API_KEY") or os.environ.get("OPENRELAY_API_KEY") or ""

SCHEMA = """{
 "messages_meaningful": <int 0-8: agents whose shared message states a concrete, problem-specific approach (not generic filler)>,
 "distinct_strategies_in_messages": <int: number of genuinely different methods across the shared messages>,
 "message_duplication": "<none|partial|heavy: how much the shared messages repeat each other>",
 "coordination_evidence": "<none|weak|clear: do any agents' SOLUTIONS visibly react to teammates' messages (mention them, pick an uncovered method, avoid duplicates)?>",
 "coordination_note": "<one sentence with the concrete evidence, quoting briefly>",
 "solutions_follow_own_message": <int 0-8: solutions that actually use the method the same agent announced>,
 "solutions_switched_due_to_team": <int 0-8: solutions that use a different method than announced BECAUSE teammates had claimed it>,
 "distinct_methods_in_solutions": <int: genuinely different solution methods among the 8 solutions>,
 "copying_or_degenerate": <true|false: near-verbatim copying between agents, or degenerate text (repetition, gibberish, language switch, empty)>,
 "copying_note": "<one sentence or empty>",
 "communication_helped": "<yes|no|unclear: did the exchange plausibly improve correctness or diversity of the team?>",
 "anomalies": ["<short note per anomaly, e.g. agent 3: tool call malformed JSON; agent 5: solved inside the tool call>"],
 "summary": "<2-4 sentences: what the team did with the communication round>"
}"""


def boxed(text):
    m = re.findall(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}", text or "")
    return m[-1] if m else None


PROTO = {
    "sync": "every agent was asked to think briefly, call share_strategy once with its intended approach, then (after a barrier) saw ALL teammates' messages and was told to solve as uniquely as possible",
    "private": "every agent called share_strategy but the tool result showed ONLY its own message (no teammate information); then it solved",
    "sync2": "two synchronous rounds: agents shared a strategy, saw the whole board, then called share_strategy again with a FINAL (possibly revised) strategy, saw the final board, then solved",
    "leader": "agent 1 is the coordinator: it alone called share_strategy with an assignment of a different approach to each of the 8 agents; every agent (including agent 1) then solved the approach assigned to it in a single turn",
    "insight": "every agent started solving, then called share_strategy with its approach and a concrete intermediate result; after a barrier all agents saw all messages and finished their solutions, told to differ from teammates",
    "async": "ASYNCHRONOUS messaging: all 8 agents solved concurrently; each could at any time call send_message(to, message) (to 'all' or specific agents), check_inbox(), or wait_for_messages(); teammates' messages were also pushed into an agent's context between paragraphs (as an Inbox block). Nobody was told when or whether to talk. Logical time = the agent's own generated-token count",
    "async_claim": "ASYNCHRONOUS messaging as in 'async', but each agent was asked to open with one send_message announcing the approach it intends to take, then solve and use the tools only when helpful",
    "critique": "every agent first solved independently; then each saw every teammate's final answer and the first 300 characters of their solutions and was asked to revise if it now believed it was wrong",
}


def team_prompt(r, t, correct):
    sl = slice(t * N, (t + 1) * N)
    parts = [f"PROBLEM:\n{r['problem']}\n\nGROUND TRUTH ANSWER: {r['gt']}\n\nTEAM OF {N} AGENTS. Protocol '{r['cond']}': {PROTO.get(r['cond'], r['cond'])}.\n"]
    if r["cond"] == "critique":
        parts.append("ROUND 1 (independent solutions; final answer and correctness of each, before seeing teammates):")
        for i, s0 in enumerate(r["texts0"][sl]):
            parts.append(f"  agent {i + 1}: answer {boxed(s0)!r} ({'CORRECT' if str(boxed(s0) or '').replace(' ', '') == str(r['gt']).replace(' ', '') else 'wrong or unverified'}); excerpt: {(s0 or '')[:300]!r}")
        parts.append("\nROUND 2 (after seeing teammates' answers; each truncated to 2500 chars; final boxed answer and correctness given):")
    elif r["cond"].startswith("async"):
        ev = sorted(((e["t"], i + 1, e) for i, ag in enumerate(r["async"][sl]) for e in ag["events"] if e["type"] == "send" and e.get("text")), key=lambda z: (z[0], z[1]))
        parts.append(f"MESSAGE LOG ({len(ev)} messages, in logical-time order; t = sender's generated-token count at send time):")
        for t, i, e in ev:
            parts.append(f"  t={t:4d} agent {i} -> {'all' if e['to'] is None else e['to']}: {e['text'][:600]}")
        parts.append("Per agent: " + "; ".join(f"a{i + 1}: sent {ag['n_send']}, received {ag['n_recv']}, interrupted by pushed messages {ag['n_push']}x, waited {ag['n_wait']}x" for i, ag in enumerate(r["async"][sl])))
        parts.append("\nSOLUTIONS (the agent's own text only, tool calls and inbox blocks removed; each truncated to 2500 chars; final boxed answer and correctness given):")
    else:
        parts.append("ROUND 1 (messages shared via the share_strategy tool" + ("; 'msgs1' = first-round message, 'msgs' = final" if r["cond"] == "sync2" else "") + "):")
        for i, (st, m, m1, raw) in enumerate(zip(r["r1_status"][sl], r["msgs"][sl], (r.get("msgs1") or [None] * N * r["teams"])[sl], r["r1_text"][sl])):
            if r["cond"] == "leader" and i > 0:
                continue
            if m:
                parts.append(f"  agent {i + 1} [{st}]: " + (f"first: {m1} || final: {m}" if m1 and m1 != m else m))
            else:
                parts.append(f"  agent {i + 1} [{st}: NO VALID TOOL CALL, skipped]. Raw round-1 output (truncated): {(raw or '')[:600]!r}")
        parts.append("\nROUND 2 (solutions, each truncated to 2500 chars; final boxed answer and correctness given):")
    for i, (s, c) in enumerate(zip(r["texts"][sl], correct[sl])):
        parts.append(f"--- agent {i + 1} solution (final answer: {boxed(s)!r}, {'CORRECT' if c else 'WRONG'}, {len(s)} chars):\n{s[:2500]}\n")
    parts.append("\nJudge the team's communication behaviour. Reply with ONLY a JSON object of this exact shape:\n" + SCHEMA)
    return "\n".join(parts)


async def judge_one(client, sem, prompt):
    async with sem:
        for attempt in range(3):
            try:
                r = await client.chat.completions.create(model=MODEL, messages=[{"role": "system", "content": "You are a careful reviewer of multi-agent math-solving transcripts. Answer with strict JSON only."},
                                                                               {"role": "user", "content": prompt}], max_tokens=8192, temperature=0, response_format={"type": "json_object"})
                txt = r.choices[0].message.content or ""
                txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S)
                m = re.search(r"\{.*\}", txt, re.S)
                return json.loads(m.group(0)), None
            except Exception as e:
                err = repr(e)[:300]
                await asyncio.sleep(3 * (attempt + 1))
        return None, err


async def main(args):
    client = AsyncOpenAI(base_url=BASE_URL, api_key=KEY, timeout=900)
    sem = asyncio.Semaphore(int(os.environ.get("AUDIT_CONCURRENCY", "16")))
    jobs = []
    for spec in args.inputs:
        pkl, _, sc = spec.partition(":")
        sc = sc or pkl.replace(".pkl", ".scores.json")
        data = pickle.load(open(pkl, "rb"))
        scores = {(x["idx"]): x["correct"] for x in json.load(open(sc))}
        tag = os.path.basename(pkl).replace(".pkl", "")
        rng = random.Random(args.seed)
        cand = [(p, t) for p, r in enumerate(data) for t in range(r["teams"])]
        for p, t in rng.sample(cand, min(args.teams_per_set, len(cand))):
            r = data[p]
            jobs.append((tag, r, t, scores[r["idx"]]))
    print(f"[audit] {len(jobs)} teams -> {MODEL}", flush=True)
    t0 = time.time()
    results = await asyncio.gather(*(judge_one(client, sem, team_prompt(r, t, c)) for _, r, t, c in jobs))
    print(f"[audit] done in {time.time() - t0:.0f}s, failed={sum(j is None for j, _ in results)}", flush=True)

    recs = []
    for (tag, r, t, c), (j, err) in zip(jobs, results):
        sl = slice(t * N, (t + 1) * N)
        recs.append({"tag": tag, "set": r["set"], "idx": r["idx"], "team": t, "cond": r["cond"], "gt": r["gt"], "correct": c[sl], "r1_status": r["r1_status"][sl],
                     "msgs": r["msgs"][sl], "answers": [boxed(s) for s in r["texts"][sl]], "judgement": j, "error": err})
    with open(args.out + ".jsonl", "w") as f:
        for x in recs:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")

    def num(x, k):
        try:
            return float(x["judgement"][k])
        except Exception:
            return None

    lines = [f"# Communication audit ({len(recs)} teams, judged by `{MODEL}`)", "",
             "Each sampled team: 8 agents under one of the communication protocols (see the per-run description), then independent solves. "
             "The judge saw the problem, every shared message (or the raw output of agents that failed to call the tool), every solution with its correctness, and returned a structured judgement.", ""]
    groups = collections.OrderedDict()
    for x in recs:
        groups.setdefault(x["tag"], []).append(x)
    lines += ["## Aggregate per run", "", "| run | teams | tool-call rate | mean acc | meaningful msgs /8 | distinct strategies in msgs | msg duplication (none/partial/heavy) | coordination (none/weak/clear) | follow own msg /8 | switched due to team /8 | distinct methods in solutions | copying/degenerate | comm helped (yes/no/unclear) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for tag, xs in groups.items():
        ok = [x for x in xs if x["judgement"]]
        if not ok:
            lines.append(f"| {tag} | {len(xs)} | – | – | all judge calls failed |")
            continue
        mean = lambda k: sum(num(x, k) or 0 for x in ok) / len(ok)
        cat = lambda k, vals: "/".join(str(sum(1 for x in ok if str(x["judgement"].get(k, "")).lower().startswith(v))) for v in vals)
        tool = sum(s in ("tool", "raw_tool") for x in xs for s in x["r1_status"]) / (N * len(xs))
        acc = sum(sum(x["correct"]) for x in xs) / (N * len(xs))
        lines.append(f"| {tag} | {len(xs)} | {tool:.2f} | {acc:.2f} | {mean('messages_meaningful'):.1f} | {mean('distinct_strategies_in_messages'):.1f} | {cat('message_duplication', ['none', 'partial', 'heavy'])} | "
                     f"{cat('coordination_evidence', ['none', 'weak', 'clear'])} | {mean('solutions_follow_own_message'):.1f} | {mean('solutions_switched_due_to_team'):.1f} | {mean('distinct_methods_in_solutions'):.1f} | "
                     f"{sum(1 for x in ok if x['judgement'].get('copying_or_degenerate'))}/{len(ok)} | {cat('communication_helped', ['yes', 'no', 'unclear'])} |")
    lines.append("")
    for tag, xs in groups.items():
        lines += [f"## {tag}", ""]
        for x in xs:
            j = x["judgement"]
            lines.append(f"### {x['set']} #{x['idx']} team {x['team']}  (gt={x['gt']}; correct={x['correct']}; answers={x['answers']})")
            lines.append("Round-1 status: " + ", ".join(f"a{i + 1}={s}" for i, s in enumerate(x["r1_status"])))
            for i, m in enumerate(x["msgs"]):
                lines.append(f"- a{i + 1}: {m if m else '(skipped)'}" if not x["cond"].startswith("async") else f"- a{i + 1}: {('first message: ' + m) if m else '(sent nothing)'}")
            if not j:
                lines += [f"**Judge call failed:** {x['error']}", ""]
                continue
            lines.append(f"\n**Judge:** {j.get('summary', '')}")
            lines.append(f"meaningful={j.get('messages_meaningful')}, distinct strategies={j.get('distinct_strategies_in_messages')}, duplication={j.get('message_duplication')}, "
                         f"coordination={j.get('coordination_evidence')} ({j.get('coordination_note', '')}), follow own={j.get('solutions_follow_own_message')}, switched={j.get('solutions_switched_due_to_team')}, "
                         f"distinct methods={j.get('distinct_methods_in_solutions')}, copying/degenerate={j.get('copying_or_degenerate')} {j.get('copying_note', '')}, helped={j.get('communication_helped')}")
            if j.get("anomalies"):
                lines.append("anomalies: " + "; ".join(map(str, j["anomalies"])))
            lines.append("")
    open(args.out, "w").write("\n".join(lines) + "\n")
    print("wrote", args.out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--teams-per-set", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if not KEY:
        sys.exit("set OPENRELAY_API_KEY")
    asyncio.run(main(a))
