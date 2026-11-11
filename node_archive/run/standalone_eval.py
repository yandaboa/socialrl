import os, sys, time, json
import pandas as pd
from vllm import LLM, SamplingParams
from transformers import AutoTokenizer

def main():
    model = os.environ.get("MODEL", "Qwen/Qwen3-4B-Base")
    path = sys.argv[1]
    n = int(os.environ.get("N", "1")); max_tokens = int(os.environ.get("MAXTOK", "2048"))
    limit = int(os.environ.get("LIMIT", "0"))
    llm = LLM(model=model, dtype="bfloat16", gpu_memory_utilization=float(os.environ.get("UTIL", "0.35")),
              max_model_len=1024 + max_tokens, enforce_eager=True, enable_prefix_caching=True)
    if os.environ.get("SKIP_PD"):
        df = None; msgs = [[{"role": "user", "content": "What is 2+3? Put the answer in \\boxed{}."}]] * (limit or 40)
    else:
        df = pd.read_parquet(path)
        if limit: df = df.iloc[:limit]
        msgs = [list(p) for p in df["prompt"]]
    if os.environ.get("SKIP_TOK"):
        prompts = [m[0]["content"] for m in msgs]
    else:
        tok = AutoTokenizer.from_pretrained(model)
        prompts = [tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False) for m in msgs]
    print("example prompt:\n", prompts[0][:500])
    sp = SamplingParams(temperature=float(os.environ.get("TEMP","1.0")), top_p=1.0, max_tokens=max_tokens, n=n, seed=0)
    t = time.time(); outs = llm.generate(prompts, sp); print("gen time", round(time.time() - t, 1))
    if df is None:
        print("RESULT ok:", outs[0].outputs[0].text[:100]); return
    import verl.utils.reward_score as rs
    score_fn = getattr(rs, "default_compute_score", None) or getattr(rs, "_default_compute_score")
    tot = 0; cnt = 0; per = []
    for row, o in zip(df.itertuples(), outs):
        gt = row.reward_model["ground_truth"]; ds = row.data_source
        s = [score_fn(ds, c.text, gt) for c in o.outputs]
        s = [x["score"] if isinstance(x, dict) else x for x in s]
        per.append(sum(s) / len(s)); tot += sum(s); cnt += len(s)
    print("per-prompt first 40:", per[:40])
    print(f"{os.path.basename(os.path.dirname(path))}: mean@{n} accuracy = {tot/cnt:.4f} over {len(df)} prompts")
    print("sample response 0:\n", outs[0].outputs[0].text[:600])
    print("sample response 1:\n", outs[1].outputs[0].text[:600])

if __name__ == "__main__":
    main()
