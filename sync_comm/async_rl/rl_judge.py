"""Clustering judge (same prompt as Poly-EPO training: math_cluster_fn) and math_verify correctness, used by rl_train.py."""
import asyncio, importlib.util, json, os, signal
from openai import AsyncOpenAI

_spec = importlib.util.spec_from_file_location("cluster_prompts", os.environ.get("CLUSTER_PROMPTS", "/root/work/polyepo_fast/verl/trainer/ppo/cluster_prompts.py"))
_mod = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_mod)
math_cluster_fn = _mod.math_cluster_fn

_verify = None


def _init_verify():
    global _verify
    from math_verify.metric import math_metric
    from math_verify.parser import ExprExtractionConfig, LatexExtractionConfig
    _verify = math_metric(gold_extraction_target=(LatexExtractionConfig(),), pred_extraction_target=(ExprExtractionConfig(), LatexExtractionConfig()))


class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def correct(text, gt):
    if _verify is None:
        _init_verify()
        signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(2)
    try:
        s, _ = _verify([f"\\boxed{{{gt}}}"], [text or ""])
        return int(float(s) > 0.5)
    except Exception:
        return 0
    finally:
        signal.alarm(0)


MAX_CHARS = 8000  # per response (~2.5k tokens): keeps 8 responses inside the judge KV budget; the method is decided early in a solution


async def cluster_one(client, sem, context, responses, model, max_tokens=3072):
    async with sem:
        responses = [(r if len(r) <= MAX_CHARS else r[:MAX_CHARS] + "\n...[truncated]") for r in responses]
        sys_p, user_p = math_cluster_fn(context, responses)
        n = len(responses)
        item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
        schema = {"type": "object", "properties": {str(i): item for i in range(1, n + 1)}, "required": [str(i) for i in range(1, n + 1)]}
        for attempt in range(2):
            try:
                r = await client.chat.completions.create(model=model, messages=[{"role": "user", "content": f"{sys_p}\n\n{user_p}"}], temperature=0.0, max_tokens=max_tokens,
                                                         response_format={"type": "json_schema", "json_schema": {"name": "clusters", "schema": schema}},
                                                         extra_body={"chat_template_kwargs": {"enable_thinking": False}})
                d = json.loads(r.choices[0].message.content)
                return [int(d[str(i)]["cluster_id"]) for i in range(1, n + 1)]
            except Exception as e:
                err = e
                await asyncio.sleep(2)
        print(f"[judge] failed, defaulting to distinct: {err!r}"[:300], flush=True)
        return list(range(1, n + 1))


async def cluster_all(jobs, base_url, model="judge", concurrency=64):
    """jobs: list of (context, responses) -> list of cluster-id lists"""
    client = AsyncOpenAI(base_url=base_url, api_key="EMPTY", timeout=600)
    sem = asyncio.Semaphore(concurrency)
    try:
        return await asyncio.gather(*(cluster_one(client, sem, c, r, model) for c, r in jobs))
    finally:
        await client.close()
