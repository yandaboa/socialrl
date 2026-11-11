import httpx, json, sys
from transformers import AutoTokenizer
U = sys.argv[1]
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B")
p = tok.apply_chat_template([{"role": "user", "content": "Prove that there are infinitely many primes, then compute the sum of the first 50 primes. Reason step by step."}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
ids = tok(p, add_special_tokens=False).input_ids
c = httpx.Client(timeout=600)
def comp(ids, n):
    r = c.post(U + "/completions", json={"model": "policy", "prompt": ids, "max_tokens": n, "temperature": 1.0, "return_token_ids": True, "ignore_eos": True}).json()
    u = r["usage"]; return r["choices"][0]["token_ids"], (u.get("prompt_tokens_details") or {}).get("cached_tokens")
seq = list(ids)
print("prompt", len(seq))
for piece in range(5):
    new, cached = comp(seq, 1024)
    print(f"piece {piece}: sent {len(seq)} cached {cached} (expect ~{(len(seq)//528)*528})")
    seq += new
    seq += tok("\n<tool_response>\nok\n</tool_response>\n", add_special_tokens=False).input_ids if piece % 2 else []
