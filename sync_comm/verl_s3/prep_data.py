"""Polaris-53K (train) and the first 100 MATH-500 problems of prompts.json (val, same set as async_rl/rl_train.py evals)
-> verl parquet.  The agent loop builds its own s^3 prompt from extra_info.problem; `prompt` only feeds verl's dataset."""
import json, os, sys
import pandas as pd
from transformers import AutoTokenizer
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, S)
from gen_sync import problem_text
out = sys.argv[1]; os.makedirs(out, exist_ok=True)


def row(p, gt, src, i):
    return {"data_source": src, "prompt": [{"role": "user", "content": p}], "agent_name": "s3_team", "ability": "math",
            "reward_model": {"style": "rule", "ground_truth": str(gt)}, "extra_info": {"problem": p, "answer": str(gt), "index": i}}


tr = [json.loads(l) for l in open("/workspace/data/polaris/polaris-data-53K.jsonl")]
pd.DataFrame([row(x["problem"].strip(), x["answer"], "polaris", i) for i, x in enumerate(tr)]).to_parquet(f"{out}/train.parquet")
ptok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base")
ev = [r for r in json.load(open(f"{S}/prompts.json")) if r["set"] == "math_500"][:100]
pd.DataFrame([row(problem_text(ptok, r["prompt_ids"]), r["gt"], "math_500", i) for i, r in enumerate(ev)]).to_parquet(f"{out}/val.parquet")
print(len(tr), len(ev))
