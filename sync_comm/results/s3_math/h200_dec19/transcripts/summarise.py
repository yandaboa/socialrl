"""What the agents are actually doing, read by a stronger model (DeepSeek on the OpenRelay endpoint, as in s3_math/rl_diversity_audit.py).
One team per sampled held-out problem and checkpoint (the same problems for every checkpoint, 30 hard / 30 medium / 30 easy by the
base-model difficulty index). The reader is not told which checkpoint a team comes from. Output: reads.jsonl (one JSON per team).
Usage: python summarise.py [--per 30] [--conc 12]"""
import argparse, asyncio, json, os, random, re
from openai import AsyncOpenAI
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk")
KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
cl = AsyncOpenAI(base_url=os.environ.get("AUDIT_BASE_URL", "https://inference.openrelay.inc/v1"), api_key=KEY, timeout=600)
MODEL = os.environ.get("AUDIT_MODEL", "openrelay/deepseek-v4.1-flash-abliterated")
TAGS = ["h_sft", "h_poly100", "h_poly200", "h_any100", "h_any200"]
ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=30); ap.add_argument("--conc", type=int, default=12); ap.add_argument("--head", type=int, default=6000); ap.add_argument("--tail", type=int, default=3000)
a = ap.parse_args()
strata = json.load(open(os.path.join(HERE, "../../../../s3_math/data/rl/train_difficulty_index.json")))["heldout_counts"]
def group(i):
    c = strata.get(i.split("/")[-1], strata.get(i)); return None if c is None else ("hard" if c == 0 else "medium" if c <= 2 else "easy")

QUESTIONS = '''Reply with JSON only:
{"agents": [ <one object per agent, in the order given> {
    "claimed_method": "<the method name the agent claimed on the board, or null>",
    "executed": "<claimed | different | none>  (did the written mathematics carry out the claimed method, a different one, or no real method)",
    "quality": "<sound | flawed | nonsense>  (sound: valid reasoning toward the answer, even if unfinished; flawed: real mathematics with an error; nonsense: invented facts, a method that does not apply to this problem, or steps that do not follow)",
    "used_teammates": "<ignored | acknowledged_only | changed_method | checked_against | adopted_answer>  (what the agent did with what teammates posted)",
    "ending": "<derived | guessed | cut_off | degenerate>  (how its final answer came about; degenerate: repetition, quoting its instructions, filler)"} ],
 "distinct_methods_executed": <int 0-4: genuinely different solution methods actually carried out across the four agents, ignoring names>,
 "distinct_correct_methods": <int 0-4: the same among agents whose final answer is correct>,
 "relabelled_same_method": <true|false: at least two agents claim different method names but do essentially the same computation>,
 "decorative_method_names": <int 0-4: agents whose claimed method name is unusual or impressive-sounding but does not fit the problem or is not used>,
 "board_use": "<claims_only | claims_and_reports | real_exchange>  (real_exchange: some agent visibly changes what it does because of a message)",
 "why_failed": "<null if some agent is correct, otherwise one of: arithmetic_slip | wrong_setup | hard_problem_no_progress | nonsense_methods | ran_out_of_budget | converged_on_wrong_answer>",
 "summary": "<2-3 plain sentences: what this team did and how it ended>"}'''

def render(r):
    log = "\n".join(f"[{m['from']} -> {m['to']}] {m['text'][:400]}" for m in r["log"]) or "(no messages)"
    parts = []
    for i, x in enumerate(r["agents"]):
        t = x["text"] or ""; t = t if len(t) <= a.head + a.tail else t[:a.head] + f"\n[... {len(t) - a.head - a.tail} characters left out ...]\n" + t[-a.tail:]
        parts.append(f"### Agent {i + 1} = {x['agent_id']} (final answer {x['answer']!r}, {'CORRECT' if x['correct'] else 'wrong'}, {x['gen_tokens']} tokens)\n{t}")
    return (f"PROBLEM:\n{r['problem'][:2000]}\n\nREFERENCE ANSWER: {r['gt']}\n\nFour agents worked on this problem at the same time. Each could post short messages to a shared board (CLAIM: a method it "
            f"intends to use; REPORT: its answer) and read the others' messages. Below are the board and each agent's full working (long workings are cut in the middle). Lines starting with \"Read:\" "
            f"are the agent's own note of what it read on the board.\n\nBOARD, in order:\n{log}\n\n" + "\n\n".join(parts) +
            "\n\nJudge the mathematics actually written, not what an agent says about itself.\n\n" + QUESTIONS)

async def read(r, sem):
    async with sem:
        err = None
        for _ in range(3):
            try:
                x = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": render(r)}], temperature=0, max_tokens=int(os.environ.get("MAXTOK", 8000)))      # a few long teams need more room: MAXTOK=20000 on the retry pass
                j = json.loads(re.search(r"\{.*\}", x.choices[0].message.content or "", re.S).group(0))
                if len(j.get("agents", [])) == 4: return j
                err = "not 4 agents"
            except Exception as e:
                err = e; await asyncio.sleep(3)
    print("fail", r["id"], repr(err)[:200]); return None

async def main():
    rows = {t: {} for t in TAGS}
    for t in TAGS:
        for l in open(f"{D}/{t}/polaris_test.jsonl"):
            r = json.loads(l)
            if r["team"] == 0: rows[t][r["id"]] = r
    ids = sorted(set.intersection(*(set(v) for v in rows.values()))); rng = random.Random(0); pick = []
    for g in ("hard", "medium", "easy"):
        c = [i for i in ids if group(i) == g]; rng.shuffle(c); pick += c[:a.per]
    out_path = os.path.join(HERE, "reads.jsonl"); done = {(x["tag"], x["id"]) for x in map(json.loads, open(out_path))} if os.path.exists(out_path) else set()
    sem = asyncio.Semaphore(a.conc); out = open(out_path, "a")
    async def one(t, i):
        if (t, i) in done: return
        r = rows[t][i]; j = await read(r, sem)
        if j: out.write(json.dumps({"tag": t, "id": i, "group": group(i), "correct": [int(x["correct"]) for x in r["agents"]], "tokens": [x["gen_tokens"] for x in r["agents"]], **j}, ensure_ascii=False) + "\n"); out.flush()
    await asyncio.gather(*(one(t, i) for t in TAGS for i in pick))
    print("teams read:", sum(1 for _ in open(out_path)))
asyncio.run(main())
