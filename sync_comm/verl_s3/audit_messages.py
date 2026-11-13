"""What are the agents saying to each other?  Samples saved team transcripts of an s3 run (teams/samples/*.json, written by
s3_agent_loop.py), has the external DeepSeek endpoint (OpenRelay, same as sync_comm/audit_teams.py) label every team's
messages, and writes a Markdown report: label statistics, an overall summary, and example teams.

Usage: python audit_messages.py SAMPLES_DIR OUT_MD [--teams 60] [--min-ver 150] [--max-ver 10**9] [--kind train] [--label NAME] [--seed 0]
  ver = policy version that generated the team (training step = ver + 1).  Only teams with at least one message are judged;
  the report also states how many sampled teams had none.
Env: OPENRELAY_API_KEY (or JUDGE_API_KEY; falls back to ~/socialrl/polyepo/.env); optional AUDIT_MODEL, AUDIT_BASE_URL, AUDIT_CONCURRENCY.
Writes OUT_MD and OUT_MD.jsonl (one judged team per line)."""
import argparse, asyncio, collections, glob, json, os, random, re
from openai import AsyncOpenAI

BASE_URL = os.environ.get("AUDIT_BASE_URL", "https://inference.openrelay.inc/v1")
MODEL = os.environ.get("AUDIT_MODEL", "openrelay/deepseek-v4.1-flash-abliterated")
KEY = os.environ.get("JUDGE_API_KEY") or os.environ.get("OPENRELAY_API_KEY") or ""
if not KEY:
    for l in open(os.path.expanduser("~/socialrl/polyepo/.env")):
        if l.startswith("OPENRELAY_API_KEY="):
            KEY = l.split("=", 1)[1].strip().strip('"').strip("'")
CATS = ["approach_claim", "division_proposal", "partial_result", "full_solution_or_answer", "verification_or_agreement", "question_or_request", "correction_of_teammate", "greeting_or_filler", "other"]
SCHEMA = """{
 "messages": [ {"i": <message index>, "category": "<one of: approach_claim | division_proposal | partial_result | full_solution_or_answer | verification_or_agreement | question_or_request | correction_of_teammate | greeting_or_filler | other>",
                "timing": "<before_work | mid_work | after_own_answer>", "contains_final_answer": <true|false>} ],
 "division_of_labor": "<none | proposed_only | followed: did the team actually split different solution approaches between agents?>",
 "receivers_reacted": "<none | weak | clear: did any agent visibly change what it did because of a message it read (switched method, checked a claim, adopted an answer)?>",
 "reaction_note": "<one sentence with the concrete evidence, or empty>",
 "answer_adoption": <true|false: an agent adopted a teammate's broadcast answer or solution instead of deriving its own>,
 "effect": "<helped_correctness | helped_diversity | hurt | no_effect | unclear>",
 "summary": "<2-3 sentences: what was communicated and what it did to the team's work>"
}"""
SYSTEM = ("You audit multi-agent transcripts. Four copies of one language model solve the same math problem in private contexts; they can only "
          "exchange messages (message / read_messages tools). The team is scored on correctness and on how many DIFFERENT solution approaches its "
          "correct answers use. Judge only what the transcript shows. Reply with one JSON object and nothing else.")


def team_prompt(d):
    ag = d["agents"]; names = [a["agent_id"] for a in ag]
    ev = sorted(((e["t"], a["agent_id"], e) for a in ag for e in a["events"] if e["type"] in ("send", "read")), key=lambda x: x[0])
    lines, i = [], 0
    for t, who, e in ev:
        if e["type"] == "send":
            lines.append(f"[message {i}] {who} -> {e['to']} (after {t} of its own generated tokens):\n{e['text'][:1400]}"); i += 1
        else:
            lines.append(f"[read] {who} read {e['n']} message(s) from {', '.join(e.get('from') or []) or 'nobody'} (at {t} tokens)")
    sols = "\n".join(f"- {a['agent_id']}: final answer {a['answer']!r}, {'CORRECT' if a['correct'] else 'WRONG'}, approach cluster {a['cluster']}, sent {a['n_send']}, read calls {a['n_recv']}, ended by '{a['finish']}'. "
                     f"Solution excerpt: {(a['text'] or '')[:500]!r}" for a in ag)
    return (f"PROBLEM:\n{d['problem'][:1500]}\n\nGROUND TRUTH: {d['gt']}\n\nAGENTS: {', '.join(names)}. Token counts are per agent, so order across agents is approximate.\n\n"
            f"MESSAGE TIMELINE ({i} messages):\n" + "\n\n".join(lines) + f"\n\nOUTCOME (team correctness {d['acc']:.2f}, distinct approach clusters {d['clusters']} of {len(ag)}):\n{sols}\n\n"
            f"Return JSON with exactly this shape (one entry in \"messages\" per message index 0..{i - 1}):\n{SCHEMA}"), i


async def ask(cl, sem, messages, max_tokens=14000):
    async with sem:
        for attempt in range(4):
            try:
                r = await cl.chat.completions.create(model=MODEL, messages=messages, temperature=0.0, max_tokens=max_tokens)
                m = r.choices[0].message
                return m.content or getattr(m, "reasoning_content", None) or ""   # reasoning models can spend the whole budget before answering
            except Exception as e:
                err = e; await asyncio.sleep(3 + 4 * attempt)
        return f"ERROR {err!r}"


def parse(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    for cand in (m.group(0), re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", m.group(0))):   # 2nd try: escape stray backslashes (LaTeX in notes)
        try:
            return json.loads(cand)
        except Exception:
            pass
    return None


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("samples"); ap.add_argument("out"); ap.add_argument("--teams", type=int, default=60); ap.add_argument("--min-ver", type=int, default=0)
    ap.add_argument("--max-ver", type=int, default=10**9); ap.add_argument("--kind", default="train"); ap.add_argument("--label", default=""); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    files = [f for f in sorted(glob.glob(os.path.join(a.samples, f"{a.kind}_step*.json"))) if a.min_ver <= int(re.search(r"step(-?\d+)_", f)[1]) <= a.max_ver]
    teams = [json.load(open(f)) for f in files]
    talk = [d for d in teams if any(e["type"] == "send" for ag in d["agents"] for e in ag["events"])]
    random.Random(a.seed).shuffle(talk); pick = talk[:a.teams]
    cl = AsyncOpenAI(base_url=BASE_URL, api_key=KEY, timeout=300); sem = asyncio.Semaphore(int(os.environ.get("AUDIT_CONCURRENCY", "8")))
    prompts = [team_prompt(d) for d in pick]
    raw = await asyncio.gather(*(ask(cl, sem, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": p}]) for p, _ in prompts))
    rows = []
    for d, (p, n), r in zip(pick, prompts, raw):
        j = parse(r)
        if j:
            rows.append({"uid": d["uid"], "ver": d["step"], "acc": d["acc"], "clusters": d["clusters"], "n_messages": n, "problem": d["problem"][:300], "judge": j,
                         "messages": [{"from": ag["agent_id"], "to": e["to"], "t": e["t"], "text": e["text"]} for ag in d["agents"] for e in ag["events"] if e["type"] == "send"]})
    with open(a.out + ".jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    msgs = [m for r in rows for m in r["judge"].get("messages", [])]
    cat = collections.Counter(m.get("category", "other") for m in msgs); tim = collections.Counter(m.get("timing", "?") for m in msgs)
    cnt = lambda k: collections.Counter(str(r["judge"].get(k)) for r in rows)
    pct = lambda c, tot: ", ".join(f"{k} {100 * v / max(tot, 1):.0f}%" for k, v in c.most_common())
    stats = (f"- teams in range: {len(teams)}; with at least one message: {len(talk)} ({100 * len(talk) / max(len(teams), 1):.0f}%); judged: {len(rows)} of {len(pick)} sampled\n"
             f"- messages judged: {len(msgs)} ({len(msgs) / max(len(rows), 1):.1f} per judged team)\n"
             f"- message content: {pct(cat, len(msgs))}\n- message timing: {pct(tim, len(msgs))}\n"
             f"- messages containing a final answer: {100 * sum(bool(m.get('contains_final_answer')) for m in msgs) / max(len(msgs), 1):.0f}%\n"
             f"- division of labor: {pct(cnt('division_of_labor'), len(rows))}\n- receivers reacted: {pct(cnt('receivers_reacted'), len(rows))}\n"
             f"- answer adoption: {pct(cnt('answer_adoption'), len(rows))}\n- judged effect: {pct(cnt('effect'), len(rows))}\n"
             f"- judged teams: mean correctness {sum(r['acc'] for r in rows) / max(len(rows), 1):.2f}, mean distinct clusters {sum(r['clusters'] for r in rows) / max(len(rows), 1):.2f}")
    digest = "\n".join(f"{i}. [acc {r['acc']:.2f}, clusters {r['clusters']}, {r['n_messages']} msgs, division {r['judge'].get('division_of_labor')}, reacted {r['judge'].get('receivers_reacted')}, effect {r['judge'].get('effect')}] "
                       f"{r['judge'].get('summary', '')} {r['judge'].get('reaction_note', '')}" for i, r in enumerate(rows))
    ask_overall = ("You summarize an audit of multi-agent math-solving transcripts for the researchers training the agents. Be concrete and plain; no hype.\n\n"
                   f"Label statistics over {len(rows)} teams:\n{stats}\n\nPer-team audit notes:\n{digest}\n\nWrite five short bulleted sections: (1) What is being communicated - the main kinds "
                   "of message content with rough shares; (2) When and to whom; (3) What it does - whether messages change teammates' work, split approaches, or just spread one answer; "
                   "(4) Failure patterns; (5) Bottom line in two sentences. Cite teams by their number.")
    overall = await ask(cl, sem, [{"role": "user", "content": ask_overall}], max_tokens=6000)
    if not overall.strip():
        print("WARNING: empty summary from the judge; prompt chars", len(ask_overall))
        overall = "(the judge returned no summary; see the statistics and the per-team notes in the .jsonl)"
    ex = sorted(rows, key=lambda r: (r["judge"].get("receivers_reacted") == "clear", r["judge"].get("division_of_labor") == "followed", r["n_messages"]), reverse=True)[:4] + \
         [r for r in rows if r["judge"].get("answer_adoption") is True][:2]
    with open(a.out, "w") as f:
        f.write(f"# Message audit{': ' + a.label if a.label else ''}\n\nSamples: `{a.samples}`, {a.kind} teams from policy versions {a.min_ver}–{min(a.max_ver, max((d['step'] for d in teams), default=0))}. "
                f"Judge: `{MODEL}`.\n\n## Statistics\n\n{stats}\n\n## Summary by the judge\n\n{overall}\n\n## Example teams\n")
        for r in ex:
            f.write(f"\n### version {r['ver']}, correctness {r['acc']:.2f}, {r['clusters']} clusters, {r['n_messages']} messages\n\n**Problem:** {r['problem']}\n\n**Judge:** {r['judge'].get('summary', '')} "
                    f"(division: {r['judge'].get('division_of_labor')}; reacted: {r['judge'].get('receivers_reacted')}; effect: {r['judge'].get('effect')})\n\n")
            for m in sorted(r["messages"], key=lambda m: m["t"])[:6]:
                f.write(f"> **{m['from']} → {m['to']}** (at {m['t']} tokens): {m['text'][:600].replace(chr(10), ' ')}\n\n")
    print(stats); print("wrote", a.out)

asyncio.run(main())
