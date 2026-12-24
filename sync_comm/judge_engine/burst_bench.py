"""Replay one RL step's judge burst against a judge endpoint and report what the trainer waits for.

Builds the request rl_judge.cluster_one sends (Poly-EPO clustering rubric without the strict team rules, full solutions,
json_schema output, thinking off, temperature 0) from saved team samples (S3_JUDGE_MAX_CHARS=8000: the 8000-char head view
the November numbers in README.md were measured with), fires N of them on an arrival schedule spread over WINDOW seconds,
and prints: drain (last completion - last arrival: the time the trainer actually blocks), makespan, latency percentiles,
token totals, achieved prefill throughput, and the prefix-cache hit rate / MTP acceptance scraped from vLLM /metrics.

Usage: python burst_bench.py URL SAMPLES_DIR [--n 1024] [--window 30] [--arrival uniform|ramp|once] [--warmup 16] [--out f.json]
  uniform: evenly spread; ramp: density grows linearly toward the end (rollout tail); once: all at t=0 (worst case)
"""
import argparse, asyncio, glob, json, os, random, re, sys, time
import urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "async_rl"))
os.environ.setdefault("CLUSTER_PROMPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "judge_bench", "cluster_prompts.py"))
import rl_judge  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402


def build(d):
    rs = [(a["text"] or "") for a in d["agents"]]
    if rl_judge.MAX_CHARS:      # 0 = full solutions, as in rl_judge.cluster_one
        rs = [(r if len(r) <= rl_judge.MAX_CHARS else r[:rl_judge.MAX_CHARS] + "\n...[truncated]") for r in rs]
    sp, up = rl_judge.math_cluster_fn(d["problem"], rs)
    n = len(rs)
    item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
    schema = {"type": "object", "properties": {str(i): item for i in range(1, n + 1)}, "required": [str(i) for i in range(1, n + 1)]}
    return f"{sp}\n\n{up}", schema, n


def metrics(url):
    """Sum a few counters from vLLM's Prometheus endpoint (all DP ranks)."""
    try:
        txt = urllib.request.urlopen(url.rsplit("/v1", 1)[0] + "/metrics", timeout=10).read().decode()
    except Exception:
        return {}
    out = {}
    for k in ("prefix_cache_queries", "prefix_cache_hits", "spec_decode_num_draft_tokens", "spec_decode_num_accepted_tokens", "prompt_tokens", "generation_tokens"):
        out[k] = sum(float(v) for v in re.findall(rf"^vllm:{k}_total(?:{{[^}}]*}})? ([0-9.e+]+)$", txt, re.M))
    return out


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url"); ap.add_argument("samples")
    ap.add_argument("--n", type=int, default=1024); ap.add_argument("--window", type=float, default=30.0)
    ap.add_argument("--arrival", default="uniform", choices=["uniform", "ramp", "once"])
    ap.add_argument("--warmup", type=int, default=16); ap.add_argument("--max-tokens", type=int, default=3072)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--out")
    a = ap.parse_args()

    fs = sorted(glob.glob(os.path.join(a.samples, "train_step*.json")))
    random.Random(a.seed).shuffle(fs)
    fs = (fs * (a.n // max(len(fs), 1) + 1))[:a.n + a.warmup]   # repeats only if there are fewer samples than N
    reqs = [build(json.load(open(f))) for f in fs]
    cl = AsyncOpenAI(base_url=a.url, api_key="EMPTY", timeout=1800, max_retries=0)
    model = (await cl.models.list()).data[0].id

    async def one(req, at, t0):
        await asyncio.sleep(max(0.0, t0 + at - time.time()))
        prompt, schema, n = req; ts = time.time()
        try:
            r = await cl.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=a.max_tokens,
                                                 response_format={"type": "json_schema", "json_schema": {"name": "clusters", "schema": schema}},
                                                 extra_body={"chat_template_kwargs": {"enable_thinking": False}})
            d = json.loads(r.choices[0].message.content); ids = [int(d[str(i)]["cluster_id"]) for i in range(1, n + 1)]
            return dict(ok=1, sent=ts - t0, done=time.time() - t0, tin=r.usage.prompt_tokens, tout=r.usage.completion_tokens, ids=ids)
        except Exception as e:
            return dict(ok=0, sent=ts - t0, done=time.time() - t0, err=repr(e)[:200])

    if a.warmup:  # compile/graph warm-up and the rubric prefix enters the cache, as it would after the first RL step
        t0 = time.time(); await asyncio.gather(*(one(r, 0, t0) for r in reqs[a.n:])); print(f"warm-up {a.warmup} calls: {time.time() - t0:.1f}s")
    if a.arrival == "once":
        at = [0.0] * a.n
    elif a.arrival == "uniform":
        at = [a.window * i / max(a.n - 1, 1) for i in range(a.n)]
    else:  # ramp: CDF (t/W)^2
        at = [a.window * ((i + 1) / a.n) ** 0.5 for i in range(a.n)]

    m0 = metrics(a.url); t0 = time.time()
    R = await asyncio.gather(*(one(r, t, t0) for r, t in zip(reqs[:a.n], at)))
    m1 = metrics(a.url)
    ok = [r for r in R if r["ok"]]; lat = sorted(r["done"] - r["sent"] for r in ok)
    q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] if lat else float("nan")
    last_arrival = max(r["sent"] for r in R); last_done = max(r["done"] for r in R)
    tin = sum(r["tin"] for r in ok); tout = sum(r["tout"] for r in ok)
    d = {k: m1.get(k, 0) - m0.get(k, 0) for k in m1}
    hit = d.get("prefix_cache_hits", 0) / d["prefix_cache_queries"] if d.get("prefix_cache_queries") else None
    acc = d.get("spec_decode_num_accepted_tokens", 0) / d["spec_decode_num_draft_tokens"] if d.get("spec_decode_num_draft_tokens") else None
    summ = dict(n=a.n, arrival=a.arrival, window=a.window, ok=len(ok), failed=len(R) - len(ok),
                drain_after_last_arrival_s=round(last_done - last_arrival, 2), makespan_s=round(last_done, 2),
                latency_p50_s=round(q(.5), 2), latency_p90_s=round(q(.9), 2), latency_max_s=round(q(1), 2),
                mean_in=round(tin / max(len(ok), 1)), mean_out=round(tout / max(len(ok), 1)),
                input_tok_per_s_over_makespan=round(tin / last_done), prefix_cache_hit_rate=hit and round(hit, 3), mtp_acceptance=acc and round(acc, 3))
    print(json.dumps(summ, indent=1))
    for e in sorted({r.get("err") for r in R if not r["ok"]})[:4]:
        print("  error:", e)
    if a.out:  # requests[i] is team fs[i]; same --seed gives the same order, so runs can be compared for agreement
        json.dump(dict(summary=summ, files=[os.path.basename(f) for f in fs[:a.n]], requests=R), open(a.out, "w"))

asyncio.run(main())
