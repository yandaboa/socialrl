"""Text-model weights of a checkpoint as a bfloat16 directory in the format the servers reload (same tensor names as the
original checkpoint, text model only). --noise S adds Gaussian noise of relative size S to the MLP weights of one layer, to
check that a reload really changes the served model.   python make_weights.py --model CKPT_DIR --out DIR [--noise 0.05]"""
import argparse, glob, os, torch
from safetensors import safe_open
from safetensors.torch import save_file
ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--out", required=True); ap.add_argument("--noise", type=float, default=0.0)
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); n = 0
for i, f in enumerate(sorted(glob.glob(os.path.join(a.model, "*.safetensors")))):
    out = {}
    with safe_open(f, framework="pt", device="cpu") as sf:
        for k in sf.keys():
            if not k.startswith("model.language_model."):
                continue
            t = sf.get_tensor(k)
            if a.noise and ".layers.5.mlp." in k:
                t = t.float(); t = t + a.noise * t.std() * torch.randn_like(t)
            out[k] = t.to(torch.bfloat16)
    if out:
        save_file(out, os.path.join(a.out, f"model-{i:05d}.safetensors"), metadata={"format": "pt"}); n += len(out)
print(f"wrote {n} tensors to {a.out}")
