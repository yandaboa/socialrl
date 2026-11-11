# Compare transformers _flash_attention_forward (packed position_ids, Qwen3-like layout) flash_attn vs aiter hook
import os, sys, time, torch
sys.path.insert(0, "/root/work/aiter_build/verl_aiter_fa")
import transformers.modeling_flash_attention_utils as mfu
from transformers.modeling_flash_attention_utils import _flash_attention_forward
import aiter_fa
dev = "cuda"; H, KV, D = 32, 8, 128
torch.manual_seed(0)
lens = [37, 512, 1, 1000, 255, 1600, 3]
T = sum(lens)
pos = torch.cat([torch.arange(l) for l in lens]).view(1, -1).to(dev)
# Qwen3 layout: (b, h, s, d) transposed back to (b, s, h, d) -> non-contiguous
q0 = torch.randn(1, H, T, D, device=dev, dtype=torch.bfloat16)
k0 = torch.randn(1, KV, T, D, device=dev, dtype=torch.bfloat16)
v0 = torch.randn(1, KV, T, D, device=dev, dtype=torch.bfloat16)
do = torch.randn(1, T, H, D, device=dev, dtype=torch.bfloat16)
def run(**kw):
    q, k, v = [x.clone().requires_grad_() for x in (q0, k0, v0)]
    o = _flash_attention_forward(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), None, T, True,
                                 position_ids=pos, softmax_scale=D ** -0.5, sliding_window=None, dropout=0.0, **kw)
    assert isinstance(o, torch.Tensor), type(o)
    o.backward(do)
    return o.detach(), q.grad, k.grad, v.grad
def rel(a, b): return ((a.float() - b.float()).norm() / b.float().norm()).item()
ref = run()
print("orig varlen fn:", mfu._flash_varlen_fn.__module__)
os.environ["VERL_AITER_FA"] = "1"
assert aiter_fa.maybe_patch_aiter_flash_attn()
assert not aiter_fa.maybe_patch_aiter_flash_attn()
print("now varlen fn:", mfu._flash_varlen_fn.__name__, "dense:", mfu._flash_fn.__name__)
new = run()
print("packed uneven lens, aiter vs flash_attn:", " ".join(f"{n}={rel(a,b):.2e}" for n, a, b in zip(["o","dq","dk","dv"], new, ref)))
# dense path (single sequence, no packing)
def run_dense(n=2, s=700):
    torch.manual_seed(1)
    q, k, v = [torch.randn(n, s, h, D, device=dev, dtype=torch.bfloat16, requires_grad=True) for h in (H, KV, KV)]
    o = _flash_attention_forward(q, k, v, None, s, True, position_ids=None, softmax_scale=D ** -0.5)
    o.float().pow(2).sum().backward(); return o.detach(), q.grad, k.grad, v.grad
newd = run_dense()
mfu._flash_fn = aiter_fa._make_dense.__globals__["torch"] and __import__("flash_attn").flash_attn_func
refd = run_dense()
print("dense b=2 s=700, aiter vs flash_attn:", " ".join(f"{n}={rel(a,b):.2e}" for n, a, b in zip(["o","dq","dk","dv"], newd, refd)))
# fallback path: deterministic=True must go to flash_attn
mfu._flash_varlen_fn  # still aiter wrapper
o = _flash_attention_forward(q0.transpose(1,2), k0.transpose(1,2), v0.transpose(1,2), None, T, True, position_ids=pos, deterministic=True)
print("deterministic fallback ok", tuple(o.shape))
# no-grad (log-prob) path
with torch.no_grad():
    o = _flash_attention_forward(q0.transpose(1,2), k0.transpose(1,2), v0.transpose(1,2), None, T, True, position_ids=pos)
print("no-grad fwd rel vs ref:", f"{rel(o, ref[0]):.2e}")
