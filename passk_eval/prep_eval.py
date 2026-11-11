# Tokenize the 4 validation sets exactly like verl's RLHFDataset (chat template, add_generation_prompt=True).
import json, sys
import pandas as pd
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base")
rows = []
for name in ["math_500", "aime25", "beyondaime", "minerva"]:
    df = pd.read_parquet(f"/root/work/polyepo_fast/data/{name}/test.parquet")
    for i, r in df.iterrows():
        ids = tok.apply_chat_template(list(r["prompt"]), add_generation_prompt=True)
        rows.append({"set": name, "idx": int(i), "data_source": r["data_source"], "gt": r["reward_model"]["ground_truth"], "prompt_ids": list(map(int, ids))})
json.dump(rows, open(sys.argv[1], "w"))
print(len(rows), "prompts")
