"""Controlled judge test set with ground truth by construction.  For each problem the reference model (DeepSeek) writes
  A1..A4: four independently-worded write-ups of ONE solution method (same key steps and intermediate quantities),
  B1, B2: two write-ups of a genuinely DIFFERENT method,
  plus four plausible approach names an agent might announce.
Teams of four are then assembled (see build_dataset.py) so that claims and computations disagree.
Usage: python gen_controlled.py SAMPLES_DIR OUT_JSONL [N=70]"""
import asyncio, glob, json, os, random, re, sys
from openai import AsyncOpenAI
KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
cl = AsyncOpenAI(base_url=os.environ.get("AUDIT_BASE_URL", "https://inference.openrelay.inc/v1"), api_key=KEY, timeout=900)
MODEL = os.environ.get("AUDIT_MODEL", "openrelay/deepseek-v4.1-flash-abliterated")
PROMPT = """PROBLEM:
{problem}

KNOWN ANSWER: {gt}

Write material for testing a solution-clustering judge. Produce exactly these sections, each starting with its header line on its own line:

### METHOD_A
<=10 words naming the first solution method.
### METHOD_B
<=10 words naming a GENUINELY DIFFERENT solution method: a different key idea and different intermediate quantities, not a re-ordering or re-notation of method A. If the problem really admits only one sensible method, write NONE here and leave B1 and B2 empty.
### LABELS
Four short, plausible, mutually different approach names a student might announce for this problem (e.g. "coordinate geometry", "generating functions"), one per line. They need not describe either method.
### A1
A complete worked solution by method A, 150-350 words, in the voice of a student thinking it through, ending with the boxed answer.
### A2
The SAME method A with the same key steps and the same intermediate quantities, written independently: different wording, different variable names or notation where natural, different sentence structure. Do not change the mathematics.
### A3
Another independent write-up of the same method A (same steps and quantities), again reworded.
### A4
Another independent write-up of the same method A (same steps and quantities), again reworded.
### B1
A complete worked solution by method B, 150-350 words, ending with the boxed answer.
### B2
The same method B, independently reworded (same steps and quantities).

Do not mention "method A", "method B", the other write-ups, or these instructions inside any write-up. Do not name the method inside a write-up's first sentence."""


async def gen(d, sem):
    async with sem:
        for k in range(3):
            try:
                r = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": PROMPT.format(problem=d["problem"][:2500], gt=d["gt"])}], temperature=0.7, max_tokens=24000)
                t = r.choices[0].message.content or ""; sec = {m[0]: m[1].strip() for m in re.findall(r"### (METHOD_A|METHOD_B|LABELS|A1|A2|A3|A4|B1|B2)\s*\n(.*?)(?=\n### |\Z)", t, re.S)}
                labels = [re.sub(r'^[-*\d.\s"]+|"$', "", l).strip() for l in sec.get("LABELS", "").split("\n") if l.strip()]
                assert all(len(sec.get(x, "")) > 200 for x in ("A1", "A2", "A3", "A4")) and len(labels) >= 4
                has_b = len(sec.get("B1", "")) > 200 and len(sec.get("B2", "")) > 200 and "NONE" not in sec.get("METHOD_B", "NONE")[:8]
                return dict(uid=d["uid"], problem=d["problem"], gt=d["gt"], method_a=sec["METHOD_A"], method_b=sec.get("METHOD_B") if has_b else None, labels=labels[:4],
                            A=[sec[f"A{i}"] for i in range(1, 5)], B=[sec["B1"], sec["B2"]] if has_b else [])
            except Exception as e:
                err = e; await asyncio.sleep(4)
    print("failed", d["uid"][:8], repr(err)[:120]); return None


async def main():
    seen, T = set(), []
    fs = sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))); random.Random(0).shuffle(fs)
    for f in fs:
        d = json.load(open(f)); k = d["problem"][:200]
        if k in seen or len(d["problem"]) > 1500: continue
        seen.add(k); T.append(d)
        if len(T) >= (int(sys.argv[3]) if len(sys.argv) > 3 else 70): break
    sem = asyncio.Semaphore(35); R = [r for r in await asyncio.gather(*(gen(d, sem) for d in T)) if r]
    with open(sys.argv[2], "w") as o:
        for r in R: o.write(json.dumps(r) + "\n")
    print(f"{len(R)} problems written, {sum(bool(r['B']) for r in R)} with a second method")
asyncio.run(main())
