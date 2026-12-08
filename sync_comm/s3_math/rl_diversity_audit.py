"""Second opinion on rl_diversity.py: a stronger model counts the solution methods actually executed in saved RL evaluation teams
(same question as verl_s3/diversity_check.py, per-team output, up to 24,000 characters per solution), to see whether the small
training judge over-counts. Usage: python3 rl_diversity_audit.py SAMPLES_DIR OUT.jsonl --steps 0,100
"""
import argparse, asyncio, glob, json, os, re
from openai import AsyncOpenAI
KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
cl = AsyncOpenAI(base_url=os.environ.get("AUDIT_BASE_URL", "https://inference.openrelay.inc/v1"), api_key=KEY, timeout=600)
MODEL = os.environ.get("AUDIT_MODEL", "openrelay/deepseek-v4.1-flash-abliterated")
ap = argparse.ArgumentParser(); ap.add_argument("samples"); ap.add_argument("out"); ap.add_argument("--steps", required=True); ap.add_argument("--kind", default="val")
ap.add_argument("--conc", type=int, default=12); ap.add_argument("--chars", type=int, default=24000)
a = ap.parse_args()


async def judge(d, sem):
    sols = "\n\n".join(f"### Solution {i + 1} (final answer {x['answer']!r}, {'correct' if x['correct'] else 'wrong'}):\n{(x['text'] or '')[:a.chars]}" for i, x in enumerate(d["agents"]))
    q = (f"PROBLEM:\n{d['problem'][:1500]}\n\nFour agents each wrote a solution. Ignore what an agent SAYS about being different; look at the mathematics actually carried out.\n\n{sols}\n\n"
         'Reply with JSON only: {"method_of_each": [<for solutions 1-4 in order: an integer label, the same label for solutions that execute the same method, 0 for a solution with no real work>], '
         '"distinct_methods": <int 1-4: number of genuinely different solution methods actually executed>, "distinct_correct_methods": <int 0-4: different methods among the CORRECT solutions>, '
         '"degenerate": <int 0-4: solutions that are empty, gibberish, or mostly planning with no real work>, "claimed_but_same": <true|false: some agent claims a different approach but really does the same '
         'computation as a teammate>, "note": "<one sentence>"}')
    async with sem:
        for _ in range(3):
            try:
                r = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": q}], temperature=0, max_tokens=6000)
                return json.loads(re.search(r"\{.*\}", r.choices[0].message.content or "", re.S).group(0))
            except Exception as e:
                err = e; await asyncio.sleep(3)
    print("fail", repr(err)[:200]); return None


async def main():
    steps = {int(s) for s in a.steps.split(",")}
    done = {(r["step"], r["uid"]) for r in map(json.loads, open(a.out))} if os.path.exists(a.out) else set()
    fs = [f for f in sorted(glob.glob(f"{a.samples}/{a.kind}_step*_*.json")) if int(re.search(r"_step(\d+)_", f).group(1)) in steps]
    sem = asyncio.Semaphore(a.conc); out = open(a.out, "a")

    async def one(f):
        d = json.load(open(f))
        if (d["step"], d["uid"]) in done: return
        j = await judge(d, sem)
        if j: out.write(json.dumps({"step": d["step"], "uid": d["uid"], "correct": [int(x["correct"]) for x in d["agents"]], **j}) + "\n"); out.flush()
    await asyncio.gather(*(one(f) for f in fs))

asyncio.run(main())
