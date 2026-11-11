"""Rebuild a full HF model from a verl FSDP1 sharded checkpoint (model_world_size_W_rank_k.pt), so a run can be continued
with a different number of training GPUs (the sharded files only load at the world size they were saved with).
Usage: python fsdp_ckpt_to_hf.py CKPT_DIR/actor BASE_MODEL_DIR OUT_DIR   (optimizer state is not converted)"""
import glob, json, os, re, shutil, sys
import torch
from safetensors.torch import load_file, save_file

src, base, out = sys.argv[1:4]
files = sorted(glob.glob(os.path.join(src, "model_world_size_*_rank_*.pt")), key=lambda p: int(re.search(r"rank_(\d+)", p)[1]))
W = int(re.search(r"world_size_(\d+)", files[0])[1]); assert len(files) == W, files
full, parts = {}, {}
for f in files:
    sd = torch.load(f, weights_only=False, map_location="cpu")
    for k, v in sd.items():
        if hasattr(v, "placements"):                 # FSDP2 DTensor: this rank's slice along the sharded dim
            pl = v.placements[0]
            if hasattr(pl, "dim"):
                parts.setdefault(k, (pl.dim, []))[1].append(v._local_tensor)
            else:
                full.setdefault(k, v._local_tensor)
        elif hasattr(v, "local_shards"):             # FSDP1 ShardedTensor
            buf = full.setdefault(k, torch.empty(tuple(v.size()), dtype=v.local_shards()[0].tensor.dtype))
            for sh in v.local_shards():
                buf[tuple(slice(o, o + n) for o, n in zip(sh.metadata.shard_offsets, sh.metadata.shard_sizes))] = sh.tensor
        else:                                        # plain tensor: identical on every rank
            full.setdefault(k, v)
    del sd
    print("read", os.path.basename(f), flush=True)
for k, (dim, ps) in parts.items():
    full[k] = torch.cat(ps, dim=dim)
os.makedirs(out, exist_ok=True)
for f in os.listdir(base):                          # tokenizer / config / files the trainer does not hold
    if not f.endswith(".safetensors") and f != "model.safetensors.index.json" and os.path.isfile(os.path.join(base, f)):
        shutil.copy(os.path.join(base, f), out)
ref = {}
for f in glob.glob(os.path.join(base, "*.safetensors")):
    ref.update(load_file(f))
miss = [k for k in ref if k not in full]; extra = [k for k in full if k not in ref]
print(f"{len(full)} tensors from the checkpoint; {len(miss)} only in the base model (copied, e.g. {miss[:3]}); {len(extra)} not in base (dropped, e.g. {extra[:3]})")
bad = [k for k in ref if k in full and full[k].numel() != ref[k].numel()]; assert not bad, bad[:5]
res = {k: (full[k].to(ref[k].dtype).reshape(ref[k].shape) if k in full else ref[k]) for k in ref}
d = max(float((res[k].float() - ref[k].float()).abs().max()) for k in list(ref)[:40] if k in full)
print("max |delta| vs base over the first 40 tensors:", d)
save_file(res, os.path.join(out, "model.safetensors"), metadata={"format": "pt"})
print("wrote", out)
