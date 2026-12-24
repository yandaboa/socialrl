"""Does a server accept what the rollout harness sends (async_rl/s3_rollout.py)? Token-id prompts, returned token ids and
log-probs, seeds, stop strings kept in the output, streaming, prefix caching. Prints RESULT lines; --sample writes one sampled
completion (prompt ids, token ids, log-probs) for the trainer-side log-prob check (probe_train.py --stage lpcheck)."""
import argparse, json, re, time
import httpx

ap = argparse.ArgumentParser()
ap.add_argument("--url", required=True); ap.add_argument("--model", default="policy"); ap.add_argument("--tok", required=True); ap.add_argument("--sample", default="")
a = ap.parse_args()
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(a.tok)
c = httpx.Client(base_url=a.url, timeout=1800)
R = lambda **kw: print("RESULT " + json.dumps({"stage": "serve_check", **kw}), flush=True)
ids = tok("Problem: Let n be the number of ordered pairs (a, b) of positive integers with a + b = 100 and gcd(a, b) = 1. Find n.\nSolution: We count the", add_special_tokens=False).input_ids
base = {"model": a.model, "prompt": ids, "temperature": 1.0, "top_p": 1.0, "top_k": -1, "seed": 7, "logprobs": 0, "return_token_ids": True}


def metric(name):
    try:
        t = httpx.get(a.url.replace("/v1", "") + "/metrics", timeout=30).text
        return sum(float(m[1]) for m in re.finditer(r"^" + name + r"(?:_total)?\{[^}]*\} ([0-9.e+]+)", t, re.M))
    except Exception:
        return None


def post(body):
    t0 = time.time(); r = c.post("/completions", json=body)
    return r, time.time() - t0


try:
    r, dt = post({**base, "max_tokens": 384}); j = r.json(); ch = j["choices"][0]
    tids, lps = ch.get("token_ids"), (ch.get("logprobs") or {}).get("token_logprobs")
    R(what="token-id prompt, token ids and log-probs back", status=r.status_code, n_token_ids=len(tids or []), n_logprobs=len(lps or []), finish=ch.get("finish_reason"), s=round(dt, 2),
      usage=j.get("usage"), text=ch.get("text", "")[:80])
    if a.sample and tids and lps:
        json.dump({"prompt": ids, "tokens": tids, "lps": lps}, open(a.sample, "w"))
    r2, _ = post({**base, "max_tokens": 384}); t2 = r2.json()["choices"][0].get("token_ids")
    R(what="same seed gives the same tokens", same=t2 == tids, first_difference=next((i for i, (x, y) in enumerate(zip(t2 or [], tids or [])) if x != y), None))
except Exception as e:
    R(what="basic request", error=repr(e)[:400], body=(r.text[:400] if "r" in dir() else ""))
try:
    r, dt = post({**base, "max_tokens": 256, "stop": [". ", ".\n"], "include_stop_str_in_output": True}); ch = r.json()["choices"][0]
    R(what="stop string, kept in the output", status=r.status_code, finish=ch.get("finish_reason"), stop_reason=ch.get("stop_reason"), tail=ch.get("text", "")[-30:], n=len(ch.get("token_ids") or []))
except Exception as e:
    R(what="stop string", error=repr(e)[:400])
try:
    n, nl, fin, t0, first = 0, 0, None, time.time(), None
    with c.stream("POST", "/completions", json={**base, "max_tokens": 256, "stream": True, "stop": ["zzzz"], "include_stop_str_in_output": True}) as r:
        for line in r.iter_lines():
            if not line.startswith("data: ") or line.endswith("[DONE]"):
                continue
            ch = json.loads(line[6:])["choices"][0]
            k = len(ch.get("token_ids") or []); n += k; nl += len((ch.get("logprobs") or {}).get("token_logprobs") or [])
            first = first or (time.time() - t0 if k else None); fin = ch.get("finish_reason") or fin
    R(what="streaming with token ids and log-probs", status=r.status_code, n_token_ids=n, n_logprobs=nl, finish=fin, ttft_s=round(first or -1, 3), s=round(time.time() - t0, 2))
except Exception as e:
    R(what="streaming", error=repr(e)[:400])
try:
    import random
    rng = random.Random(3); long = [rng.randrange(1000, 100000) for _ in range(6000)]
    h0, q0 = metric("vllm:prefix_cache_hits"), metric("vllm:prefix_cache_queries")
    _, d1 = post({**base, "prompt": long, "max_tokens": 4}); _, d2 = post({**base, "prompt": long + ids, "max_tokens": 4})
    h1, q1 = metric("vllm:prefix_cache_hits"), metric("vllm:prefix_cache_queries")
    R(what="prefix cache: 6000-token prompt, then the same prompt extended", first_s=round(d1, 2), second_s=round(d2, 2), cache_hit_tokens=(h1 - h0) if None not in (h0, h1) else None,
      queried_tokens=(q1 - q0) if None not in (q0, q1) else None)
except Exception as e:
    R(what="prefix cache", error=repr(e)[:400])
