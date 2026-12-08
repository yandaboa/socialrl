"""Copy the base model's multi-token-prediction head (mtp.* tensors) into an SFT checkpoint, in place.

sft_train.py saves only the language model (transformers drops mtp.* on load), so a checkpoint cannot serve MTP speculative
decoding (the ROCm default of verl_s3/run_verl_s3.sh) until the head is put back. The head is the base model's, unchanged:
drafts are verified against the policy, so this affects speed (acceptance rate), never the sampled distribution.

Usage: python3 ops/graft_mtp.py CKPT_DIR BASE_DIR
"""
import glob, os, sys
from safetensors import safe_open
from safetensors.torch import load_file, save_file

ckpt, base = sys.argv[1], sys.argv[2]
f = os.path.join(ckpt, "model.safetensors")
sd = load_file(f)
if any(k.startswith("mtp.") for k in sd):
    print("already has mtp tensors:", sum(k.startswith("mtp.") for k in sd)); sys.exit(0)
n = 0
for g in sorted(glob.glob(os.path.join(base, "*.safetensors"))):
    with safe_open(g, "pt") as s:
        for k in s.keys():
            if k.startswith("mtp."):
                sd[k] = s.get_tensor(k); n += 1
assert n, f"no mtp.* tensors under {base}"
save_file(sd, f + ".tmp", metadata={"format": "pt"}); os.replace(f + ".tmp", f)
print(f"GRAFTED {n} mtp tensors into {f} ({len(sd)} tensors)")
