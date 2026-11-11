"""Standalone clustering judge (no verl dependency): same prompt as Poly-EPO training (cluster_prompts.math_cluster_fn),
JSON-schema output, responses truncated to fit the judge context. Usage: JUDGE_BASE_URL=... python judge_pod.py PKL OUT_JSON"""
import asyncio, importlib.util, json, os, pickle, sys
from openai import AsyncOpenAI
_spec = importlib.util.spec_from_file_location("cluster_prompts", os.environ.get("CLUSTER_PROMPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "cluster_prompts.py")))
_mod = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_mod)
math_cluster_fn = _mod.math_cluster_fn
SUFFIX = "Please reason step by step, and put your final answer within \\boxed{{}}."


async def cluster_one(client, sem, context, responses, model, max_tokens):
    async with sem:
        n = len(responses)
        item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
        schema = {"type": "object", "properties": {str(i): item for i in range(1, n + 1)}, "required": [str(i) for i in range(1, n + 1)]}
        sys_p, user_p = math_cluster_fn(context, responses)
        for attempt in range(2):
            try:
                r = await client.chat.completions.create(model=model, messages=[{"role": "user", "content": f"{sys_p}\n\n{user_p}"}], temperature=0.0, max_tokens=max_tokens,
                                                         response_format={"type": "json_schema", "json_schema": {"name": "clusters", "schema": schema}},
                                                         extra_body={"chat_template_kwargs": {"enable_thinking": False}})
                d = json.loads(r.choices[0].message.content)
                return [int(d[str(i)]["cluster_id"]) for i in range(1, n + 1)]
            except Exception as e:
                err = e; await asyncio.sleep(2)
        print(f"[judge] failed, defaulting to distinct: {err!r}"[:300], flush=True)
        return list(range(1, n + 1))


async def main():
    pkl, out = sys.argv[1], sys.argv[2]
    urls = os.environ["JUDGE_BASE_URL"].split(","); model = os.environ.get("JUDGE_MODEL", "judge")
    clients = [AsyncOpenAI(base_url=u, api_key="EMPTY", timeout=900) for u in urls]
    sem = asyncio.Semaphore(int(os.environ.get("JUDGE_MAX_CONCURRENCY", "128"))); max_tokens = int(os.environ.get("JUDGE_MAX_TOKENS", "4096"))
    data = pickle.load(open(pkl, "rb")); jobs, meta = [], []
    for r in data:
        n = r.get("n", 8); lim = 12000 if n <= 8 else 6000
        texts = [(x if len(x) <= lim else x[:lim] + "\n...[truncated]") for x in r["texts"]]
        ctx = r["problem"] + "\n" + SUFFIX
        for t in range(len(texts) // n):
            jobs.append((ctx, texts[t * n:(t + 1) * n])); meta.append((r["idx"], t))
    print("judging", len(jobs), "teams", flush=True)
    res = await asyncio.gather(*(cluster_one(clients[i % len(clients)], sem, c, rs, model, max_tokens) for i, (c, rs) in enumerate(jobs)))
    o = {}
    for (idx, t), c in zip(meta, res):
        o.setdefault(str(idx), {})[str(t)] = c
    json.dump(o, open(out, "w")); print("saved", out, "fallbacks", sum(c == list(range(1, len(c) + 1)) for c in res))


asyncio.run(main())
