"""Throughput of an OpenAI-compatible server under N concurrent streams (token-id prompts, as the rollout harness sends them).
  python bench_serve.py --url http://127.0.0.1:8210/v1 --model policy --tok MODEL_DIR --conc 16,64,128 [--prompt-tokens 1024 --max-tokens 768]
Prints one RESULT line per concurrency: output tokens/s, mean time to first token, mean time per output token."""
import argparse, asyncio, json, random, time
import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--url", required=True); ap.add_argument("--model", default="policy"); ap.add_argument("--tok", required=True)
ap.add_argument("--conc", default="16,64,128"); ap.add_argument("--prompt-tokens", type=int, default=1024); ap.add_argument("--max-tokens", type=int, default=768)
a = ap.parse_args()
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(a.tok)
base = tok("Problem: find all real x such that x^3 - 6x^2 + 11x - 6 = 0, and explain every step carefully.\n", add_special_tokens=False).input_ids


async def one(cl, i, out):
    rng = random.Random(i); ids = [rng.randrange(1000, 100000) for _ in range(a.prompt_tokens - len(base))] + base      # distinct prefixes: no cache hits between streams
    body = {"model": a.model, "prompt": ids, "max_tokens": a.max_tokens, "temperature": 1.0, "top_p": 1.0, "seed": i, "stream": True, "logprobs": 1, "return_token_ids": True}
    t0 = time.time(); first = None; n = 0
    try:
        async with cl.stream("POST", "/completions", json=body) as r:
            r.raise_for_status()
            async for line in r.aiter_lines():
                if not line.startswith("data: ") or line.endswith("[DONE]"):
                    continue
                c = json.loads(line[6:])["choices"][0]
                k = len(c.get("token_ids") or []) or (1 if c.get("text") else 0)
                if k and first is None:
                    first = time.time() - t0
                n += k
        out.append((n, first, time.time() - t0, None))
    except Exception as e:
        out.append((n, first, time.time() - t0, repr(e)[:200]))


async def main():
    async with httpx.AsyncClient(base_url=a.url, timeout=1800, limits=httpx.Limits(max_connections=1024)) as cl:
        for c in [int(x) for x in a.conc.split(",")]:
            out = []; t0 = time.time()
            await asyncio.gather(*(one(cl, 1000 * c + i, out) for i in range(c)))
            wall = time.time() - t0; ok = [o for o in out if o[3] is None and o[1] is not None]
            res = {"conc": c, "ok": len(ok), "errors": [o[3] for o in out if o[3]][:2], "out_tokens": sum(o[0] for o in out), "wall_s": round(wall, 1)}
            if ok:
                res.update(tok_s=round(sum(o[0] for o in ok) / wall), ttft_s=round(sum(o[1] for o in ok) / len(ok), 2),
                           tpot_ms=round(1000 * sum((o[2] - o[1]) / max(o[0] - 1, 1) for o in ok) / len(ok), 1))
            print("RESULT " + json.dumps(res), flush=True)

asyncio.run(main())
