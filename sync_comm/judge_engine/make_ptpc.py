"""BF16 Qwen3.8-27B -> FP8 per-channel weights / per-token dynamic activations (compressed-tensors FP8_DYNAMIC).

Why: on MI355X (vLLM 0.32 nightly, aiter 0.1.25) the official 128x128 block-scaled FP8 checkpoint runs on aiter's Triton
blockscale GEMM (14k prefill tok/s/GPU, slower than bf16's 22k), and vLLM's online per-tensor FP8 runs on hipBLASLt
_scaled_mm, which is fast (31k) but hits HIPBLAS_STATUS_INTERNAL_ERROR on the 5120x17408 down_proj at M ~1000.
Per-channel x per-token FP8 goes to aiter's gemm_a8w8 kernels instead.

Quantizes only the big projections (same set Qwen quantized in their FP8 release); linear-attention in_proj_a/b, conv,
norms, embeddings, lm_head, vision tower and the MTP head stay bf16. Writes a new directory; never edits the source.
usage: python make_ptpc.py SRC_SNAPSHOT_DIR DST_DIR   (one GPU, ~2 min for 27B)
"""
import json, os, re, shutil, sys
import torch
from safetensors.torch import load_file, save_file

SRC, DST = sys.argv[1].rstrip("/") + "/", sys.argv[2]
GROUPS = (sys.argv[3] if len(sys.argv) > 3 else "mlp,attn,lin_out,lin_in").split(",")   # which layer groups to quantize
PAT = {"mlp": r"mlp\.(gate|up|down)_proj", "attn": r"self_attn\.(q|k|v|o)_proj", "lin_out": r"linear_attn\.out_proj", "lin_in": r"linear_attn\.(in_proj_qkv|in_proj_z)"}
os.makedirs(DST, exist_ok=True)
Q = re.compile(r"^model\.language_model\.layers\.\d+\.(" + "|".join(PAT[g] for g in GROUPS) + r")\.weight$")
idx = json.load(open(SRC + "model.safetensors.index.json"))
wm, nq = {}, 0
for shard in sorted(set(idx["weight_map"].values())):
    sd = load_file(SRC + shard, device="cuda:0")
    out = {}
    for k, w in sd.items():
        if Q.match(k) and w.dim() == 2:
            wf = w.float()
            s = (wf.abs().amax(dim=1, keepdim=True) / 448.0).clamp(min=1e-12)
            out[k] = (wf / s).clamp(-448, 448).to(torch.float8_e4m3fn).cpu()
            out[k[:-len("weight")] + "weight_scale"] = s.cpu()
            nq += 1
        else:
            out[k] = w.cpu()
    save_file(out, os.path.join(DST, shard), metadata={"format": "pt"})
    wm.update({k: shard for k in out})
    print(shard, len(out), flush=True)
json.dump({"metadata": {}, "weight_map": wm}, open(os.path.join(DST, "model.safetensors.index.json"), "w"))
for f in os.listdir(SRC):
    if not f.endswith(".safetensors") and f != "model.safetensors.index.json" and not os.path.exists(os.path.join(DST, f)):
        shutil.copy(SRC + f, os.path.join(DST, f))
cfg = json.load(open(SRC + "config.json"))
cfg["quantization_config"] = {
    "quant_method": "compressed-tensors", "format": "float-quantized", "quantization_status": "compressed",
    "config_groups": {"group_0": {"targets": ["Linear"],
                                  "weights": {"num_bits": 8, "type": "float", "strategy": "channel", "dynamic": False, "symmetric": True, "observer": "minmax"},
                                  "input_activations": {"num_bits": 8, "type": "float", "strategy": "token", "dynamic": True, "symmetric": True}}},
    "ignore": ["re:.*lm_head", "re:.*visual.*", "re:.*mtp.*", "re:.*in_proj_a$", "re:.*in_proj_b$", "re:.*in_proj_ba$", "re:.*embed_tokens"]}
json.dump(cfg, open(os.path.join(DST, "config.json"), "w"), indent=2)
print("quantized", nq, "weights ->", DST)
