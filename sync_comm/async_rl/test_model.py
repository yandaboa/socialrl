"""Functional/speed test of the HF Qwen3.5 training path inside the image: bf16 fwd+bwd on a long sequence, state-dict key check."""
import glob, json, os, time, torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
m = AutoModelForImageTextToText.from_pretrained("Qwen/Qwen3.5-4B", dtype=torch.bfloat16).cuda()
m.gradient_checkpointing_enable(); m.config.use_cache = False; m.train()
idx = sorted(glob.glob("/root/work/hf_cache/hub/models--Qwen--Qwen3.5-4B/snapshots/*/model.safetensors.index.json"))[-1]
keys = set(json.load(open(idx))["weight_map"]); sd = set(m.state_dict().keys())
print("ckpt keys", len(keys), "model keys", len(sd), "ckpt-not-in-model", list(keys - sd)[:5], "model-not-in-ckpt", list(sd - keys)[:5])
print("type", type(m).__name__, "base", type(m.model).__name__, "lm_head", m.lm_head.weight.shape)
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B")
for L in (2048, 4096):
    ids = torch.randint(0, 200000, (1, L)).cuda()
    torch.cuda.synchronize(); t0 = time.time()
    with torch.autocast("cuda", dtype=torch.bfloat16):
        h = m.model(input_ids=ids).last_hidden_state
    lp = 0
    for s in range(0, L - 1, 1024):
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logits = m.lm_head(h[:, s:s + 1024]).float()
        lp = lp + torch.log_softmax(logits, -1).gather(-1, ids[:, s + 1:s + 1025, None]).sum()
    lp.backward()
    torch.cuda.synchronize(); print(f"L={L} fwd+bwd {time.time() - t0:.1f}s  peak mem {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB", flush=True)
    m.zero_grad(set_to_none=True)
