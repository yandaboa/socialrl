"""Diversity count of a team through the judge endpoint, with the training code's own judge call (rl_judge.cluster_one, strict 2, full raw text).
  from count import count;  count(problem, [solution1, ..., solution4]) -> {"clusters": [1, 1, 2, 100], "approaches": 2}   (100 = no mathematical work)
  python count.py FILE.jsonl [OUT.jsonl]      rows with "problem" and "responses" (or "agents": [{"text": ...}])
Address: JUDGE_URL (default: the pod's public address). Key: JUDGE_API_KEY, else OPENRELAY_API_KEY from ~/socialrl/polyepo/.env."""
import asyncio, json, os, sys
SC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("S3_JUDGE_STRICT", "2"); os.environ.setdefault("S3_JUDGE_MAX_CHARS", "0"); os.environ.setdefault("CLUSTER_PROMPTS", f"{SC}/cluster_prompts.py")
sys.path.insert(0, f"{SC}/async_rl"); sys.path.insert(0, SC)
from rl_judge import cluster_one, JudgeFailed
from gen_sync import SUFFIX
from openai import AsyncOpenAI
URL = os.environ.get("JUDGE_URL", "https://yanda-dsv41-dp2-kern-mxsscenv.run.openrelay.inc/v1")

def _key():
    if os.environ.get("JUDGE_API_KEY"): return os.environ["JUDGE_API_KEY"]
    f = os.path.expanduser("~/socialrl/polyepo/.env")
    return next((l.split("=", 1)[1].strip().strip('"') for l in open(f) if l.startswith("OPENRELAY_API_KEY=")), "EMPTY") if os.path.exists(f) else "EMPTY"

async def count_all(rows, conc=128):
    cl = AsyncOpenAI(base_url=URL, api_key=_key(), timeout=900); sem = asyncio.Semaphore(conc)
    async def one(p, rs):
        c = await cluster_one(cl, sem, p + "\n" + SUFFIX, rs, "judge")
        return {"clusters": list(c), "approaches": len({x for x in c if x != 100}), "failed": isinstance(c, JudgeFailed)}
    return await asyncio.gather(*(one(p, rs) for p, rs in rows))

def count(problem, responses): return asyncio.run(count_all([(problem, responses)]))[0]

if __name__ == "__main__":
    R = [json.loads(l) for l in open(sys.argv[1])]; out = asyncio.run(count_all([(r["problem"], r.get("responses") or [a["text"] or "" for a in r["agents"]]) for r in R]))
    print(f"{len(out)} teams, approaches per team {sum(o['approaches'] for o in out) / len(out):.2f}, failed {sum(o['failed'] for o in out)}")
    if len(sys.argv) > 2: open(sys.argv[2], "w").write("".join(json.dumps({**{k: r[k] for k in ("id", "team") if k in r}, **o}) + "\n" for r, o in zip(R, out)))
