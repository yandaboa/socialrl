import os, sys, time, torch, pandas as pd
from transformers import AutoTokenizer, AutoModelForCausalLM
import verl.utils.reward_score as rs
model = os.environ.get("MODEL", "Qwen/Qwen3-4B-Base"); limit = int(os.environ.get("LIMIT", "40")); maxtok = int(os.environ.get("MAXTOK", "1024"))
df = pd.read_parquet(sys.argv[1]).iloc[:limit]
tok = AutoTokenizer.from_pretrained(model); tok.padding_side = "left"
m = AutoModelForCausalLM.from_pretrained(model, dtype=torch.bfloat16, attn_implementation=os.environ.get("ATTN", "flash_attention_2")).cuda().eval()
prompts = [tok.apply_chat_template(list(p), add_generation_prompt=True, tokenize=False) for p in df["prompt"]]
tot = 0; t = time.time()
for i in range(0, len(prompts), 8):
    batch = tok(prompts[i:i+8], return_tensors="pt", padding=True).to("cuda")
    with torch.no_grad():
        g = m.generate(**batch, max_new_tokens=maxtok, do_sample=False, pad_token_id=tok.pad_token_id)
    texts = tok.batch_decode(g[:, batch["input_ids"].shape[1]:], skip_special_tokens=True)
    for row, txt in zip(df.iloc[i:i+8].itertuples(), texts):
        s = rs.default_compute_score(row.data_source, txt, row.reward_model["ground_truth"])
        tot += s["score"] if isinstance(s, dict) else s
    if i == 0: print("sample:\n", texts[0][:500])
print(f"HF greedy ({os.environ.get('ATTN','flash_attention_2')}) accuracy = {tot/len(df):.4f} over {len(df)} prompts, {round(time.time()-t)}s")
