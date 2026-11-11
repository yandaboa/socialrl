"""greedy exactness + cache reuse: generate pieces greedily, re-submitting the growing sequence; compare the final
sequence with a single uninterrupted greedy generation of the same total length."""
import httpx, sys
from transformers import AutoTokenizer
U = sys.argv[1]
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B")
c = httpx.Client(timeout=600)
def comp(ids, n):
    r = c.post(U + "/completions", json={"model": "policy", "prompt": ids, "max_tokens": n, "temperature": 0.0, "return_token_ids": True, "ignore_eos": True}).json()
    return r["choices"][0]["token_ids"], (r["usage"].get("prompt_tokens_details") or {}).get("cached_tokens")
for q in ["Prove that there are infinitely many primes, then compute the sum of the first 50 primes. Reason step by step.",
          "Find all real x with x^4 - 5x^2 + 4 = 0 and explain each step carefully, then generalize to x^4 - a x^2 + b."]:
    ids = tok(tok.apply_chat_template([{"role": "user", "content": q}], tokenize=False, add_generation_prompt=True, enable_thinking=False), add_special_tokens=False).input_ids
    seq = list(ids); hits = []
    for piece in range(4):
        new, cached = comp(seq, 1000); hits.append((len(seq), cached)); seq += new
    ref, _ = comp(list(ids), 4000)
    same = seq[len(ids):] == ref
    first_diff = next((i for i, (a, b) in enumerate(zip(seq[len(ids):], ref)) if a != b), None)
    print("cache (sent, cached):", hits, "| identical to uninterrupted greedy:", same, "first diff at", first_diff)
