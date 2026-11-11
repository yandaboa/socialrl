# Build a HF model dir from a verl FSDP checkpoint (DTensor shards along dim 0).
import glob, os, re, shutil, sys, torch
from safetensors.torch import save_file
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
ws = int(re.search(r"world_size_(\d+)", glob.glob(f"{src}/model_world_size_*_rank_0.pt")[0]).group(1))
shards = [torch.load(f"{src}/model_world_size_{ws}_rank_{r}.pt", weights_only=False, map_location="cpu") for r in range(ws)]
sd = {k: torch.cat([s[k].to_local() for s in shards], 0).to(torch.bfloat16).contiguous() for k in shards[0]}
if "lm_head.weight" in sd and torch.equal(sd["lm_head.weight"], sd["model.embed_tokens.weight"]):
    del sd["lm_head.weight"]
save_file(sd, f"{dst}/model.safetensors", metadata={"format": "pt"})
for f in os.listdir(src):
    if not f.endswith(".pt"):
        shutil.copy(f"{src}/{f}", dst)
print("merged", len(sd), "tensors from world size", ws)
