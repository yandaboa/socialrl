"""Replay one training step's judging: send its 128 teams at the real finish times of a Dec 19 H200 step (arrivals.json) and report how long the
trainer would wait after the last team finished. Usage: python replay_step.py URL ITEMS ARRIVALS_KEY [speedup=1] [think=0]  (key from JUDGE_API_KEY)"""
import asyncio, importlib.util, json, os, sys, time
import numpy as np
from openai import AsyncOpenAI
H = os.path.dirname(os.path.abspath(__file__)); url, items, key = sys.argv[1:4]; sp = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0; think = len(sys.argv) > 5 and sys.argv[5] == "1"
cp = next(p for p in (f"{H}/cluster_prompts.py", f"{H}/../cluster_prompts.py") if os.path.exists(p)); s = importlib.util.spec_from_file_location("cp", cp); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
R2 = open(next(p for p in (f"{H}/team_rules_v2.txt", f"{H}/../judge_bench/team_rules_v2.txt") if os.path.exists(p))).read()
T = [json.loads(l) for l in open(items)]; arr = [t / sp for t in json.load(open(f"{H}/arrivals.json"))[key]]; T = (T * 2)[:len(arr)]
item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
schema = {"type": "object", "properties": {str(i): item for i in range(1, 5)}, "required": list("1234")}
cl = AsyncOpenAI(base_url=url, api_key=os.environ.get("JUDGE_API_KEY") or "EMPTY", timeout=900, max_retries=0)
async def one(t, at, t0):
    await asyncio.sleep(max(0, t0 + at - time.time())); a = time.time(); sys_p, up = m.math_cluster_fn(f"[{os.urandom(6).hex()}] " + t["problem"], [f"[{os.urandom(6).hex()}] " + r for r in t["responses"]])      # unique text: only the rubric may come from the prefix cache, as in training
    kw = {} if think else dict(response_format={"type": "json_schema", "json_schema": {"name": "clusters", "schema": schema}})
    try:
        r = await cl.chat.completions.create(model="judge", messages=[{"role": "user", "content": f"{sys_p}{R2}\n\n{up}"}], temperature=0.0, max_tokens=15000 if think else 3072, extra_body={"chat_template_kwargs": {"enable_thinking": think}}, **kw); return a, time.time(), bool(r.choices[0].message.content)
    except Exception as e: return a, time.time(), repr(e)[:120]
async def main():
    t0 = time.time() + 1; R = await asyncio.gather(*(one(t, at, t0) for t, at in zip(T, arr))); lat = [b - a for a, b, _ in R]; bad = [k for *_, k in R if k is not True]
    print(f"{key} x{sp:g}: {len(R)} teams over {arr[-1]:.0f}s | failed {len(bad)} {bad[:1]} | latency p50 {np.median(lat):.1f}s p90 {np.percentile(lat, 90):.1f}s max {max(lat):.1f}s | WAIT after last team {max(b for _, b, _ in R) - max(a for a, *_ in R):.1f}s")
asyncio.run(main())
