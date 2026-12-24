"""The method count of s3_math/rl_diversity_audit.py (same question, same model, up to 24,000 characters per solution, nothing
cut from the middle) on the teams that summarise.py read, as a check that its count does not depend on its longer question or
on the cut text. Output: audit_full.jsonl. Usage: python audit_full.py"""
import asyncio, json, os, re
from openai import AsyncOpenAI
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk")
KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
cl = AsyncOpenAI(base_url="https://inference.openrelay.inc/v1", api_key=KEY, timeout=600); MODEL = "openrelay/deepseek-v4.1-flash-abliterated"
TAGS = ["h_poly200", "h_sft", "h_any200", "h_poly100", "h_any100"]; CHARS = 24000      # the three that carry the comparison first
want = {(r["tag"], r["id"]) for r in map(json.loads, open(f"{HERE}/reads.jsonl"))}

async def judge(d, sem):
    sols = "\n\n".join(f"### Solution {i + 1} (final answer {x['answer']!r}, {'correct' if x['correct'] else 'wrong'}):\n{(x['text'] or '')[:CHARS]}" for i, x in enumerate(d["agents"]))
    q = (f"PROBLEM:\n{d['problem'][:1500]}\n\nFour agents each wrote a solution. Ignore what an agent SAYS about being different; look at the mathematics actually carried out.\n\n{sols}\n\n"
         'Reply with JSON only: {"method_of_each": [<for solutions 1-4 in order: an integer label, the same label for solutions that execute the same method, 0 for a solution with no real work>], '
         '"distinct_methods": <int 1-4: number of genuinely different solution methods actually executed>, "distinct_correct_methods": <int 0-4: different methods among the CORRECT solutions>, '
         '"degenerate": <int 0-4: solutions that are empty, gibberish, or mostly planning with no real work>, "claimed_but_same": <true|false: some agent claims a different approach but really does the same '
         'computation as a teammate>, "note": "<one sentence>"}')
    async with sem:
        for _ in range(3):
            try:
                r = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": q}], temperature=0, max_tokens=12000)
                return json.loads(re.search(r"\{.*\}", r.choices[0].message.content or "", re.S).group(0))
            except Exception as e:
                err = e; await asyncio.sleep(3)
    print("fail", d["id"], repr(err)[:120]); return None

async def main():
    out_path = f"{HERE}/audit_full.jsonl"; done = {(r["tag"], r["id"]) for r in map(json.loads, open(out_path))} if os.path.exists(out_path) else set()
    sem = asyncio.Semaphore(24); out = open(out_path, "a"); todo = []
    for t in TAGS:
        for l in open(f"{D}/{t}/polaris_test.jsonl"):
            r = json.loads(l)
            if r["team"] == 0 and (t, r["id"]) in want and (t, r["id"]) not in done: todo.append((t, r))
    cut = [len(x["text"] or "") > 9000 for _, r in todo for x in r["agents"]]; print("to read", len(todo), "| agents longer than the 9,000 characters summarise.py showed:", round(sum(cut) / max(1, len(cut)), 2), flush=True)
    async def one(t, r):
        j = await judge(r, sem)
        if j: out.write(json.dumps({"tag": t, "id": r["id"], "correct": [int(x["correct"]) for x in r["agents"]], **j}) + "\n"); out.flush()
    await asyncio.gather(*(one(t, r) for t, r in todo)); print("audited:", sum(1 for _ in open(out_path)))
asyncio.run(main())
