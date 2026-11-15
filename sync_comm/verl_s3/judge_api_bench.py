"""How fast / how different is an API judge?  Sends one training step's worth of teams (the Poly-EPO clustering rubric, same 8000-char view as the
local judge) to the DeepSeek endpoint all at once and reports wall time, latency, failures, tokens, and cluster counts vs the local judge.
Usage: python judge_api_bench.py SAMPLES_DIR LO HI [N=256] [CONCURRENCY=256] [--strict]"""
import asyncio, glob, json, os, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "async_rl"))
import rl_judge
from openai import AsyncOpenAI
KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
cl = AsyncOpenAI(base_url="https://inference.openrelay.inc/v1", api_key=KEY, timeout=600, max_retries=0); MODEL = "openrelay/deepseek-v4.1-flash-abliterated"
S, LO, HI = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); pos = [a for a in sys.argv[4:] if not a.startswith("--")]
N = int(pos[0]) if pos else 256; C = int(pos[1]) if len(pos) > 1 else 256; STRICT = "--strict" in sys.argv


async def one(d, sem):
    rs = [(a["text"] or "")[:8000] for a in d["agents"]]; sp, up = rl_judge.math_cluster_fn(d["problem"], rs)
    if STRICT: sp += rl_judge.TEAM_RULES
    q = f"{sp}\n\n{up}\n\nReply with JSON only: " + '{"1": {"cluster_id": <int>}, "2": {"cluster_id": <int>}, "3": {"cluster_id": <int>}, "4": {"cluster_id": <int>}}'
    async with sem:
        t0 = time.time()
        try:
            r = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": q}], temperature=0, max_tokens=16000)
            j = json.loads(re.search(r"\{.*\}", r.choices[0].message.content or "", re.S).group(0)); ids = [int(j[str(i)]["cluster_id"]) for i in range(1, 5)]
            return dict(ok=1, t=time.time() - t0, tin=r.usage.prompt_tokens, tout=r.usage.completion_tokens, ids=ids)
        except Exception as e:
            return dict(ok=0, t=time.time() - t0, err=repr(e)[:160])


async def main():
    fs = [f for f in sorted(glob.glob(os.path.join(S, "train_step*.json"))) if LO <= int(re.search(r"step(\d+)_", f)[1]) <= HI][:N]
    T = [json.load(open(f)) for f in fs]; sem = asyncio.Semaphore(C); t0 = time.time(); R = await asyncio.gather(*(one(d, sem) for d in T)); wall = time.time() - t0
    ok = [(f, d, r) for f, d, r in zip(fs, T, R) if r["ok"]]; lat = sorted(r["t"] for _, _, r in ok); m = lambda x: sum(x) / max(len(x), 1); q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))]
    print(f"{len(T)} teams at concurrency {C}{' (strict rules)' if STRICT else ''}: wall {wall:.0f}s | ok {len(ok)} failed {len(T) - len(ok)} | latency p50 {q(.5):.0f}s p90 {q(.9):.0f}s max {lat[-1]:.0f}s")
    print(f"tokens per call: in {m([r['tin'] for *_, r in ok]):.0f} out {m([r['tout'] for *_, r in ok]):.0f}; per step ({len(T)} teams): in {sum(r['tin'] for *_, r in ok) / 1e6:.2f}M out {sum(r['tout'] for *_, r in ok) / 1e6:.2f}M")
    for e in sorted({r.get("err") for r in R if not r["ok"]})[:4]: print("  error:", e)
    nc = lambda ids: len({i for i in ids if i != 100})
    print(f"clusters per team: local judge {m([d['clusters'] for _, d, _ in ok]):.2f} | DeepSeek judge {m([nc(r['ids']) for *_, r in ok]):.2f}")
    json.dump([dict(file=os.path.basename(f), local=[a["cluster"] for a in d["agents"]], api=r["ids"]) for f, d, r in ok], open(os.environ.get("OUT", "/dev/null"), "w"))
asyncio.run(main())
