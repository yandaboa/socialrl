import sys, time, torch
from flash_attn import flash_attn_varlen_func as fa_triton
import aiter
dev = "cuda"; L = 1600; nseq = 15; T = L * nseq; H = 32; KV = 8; D = 128; hid = 2560; inter = 9728
cu = torch.arange(0, T + 1, L, device=dev, dtype=torch.int32)
def mk(*s): return torch.randn(*s, device=dev, dtype=torch.bfloat16, requires_grad=True)
q = mk(T, H, D); k = mk(T, KV, D); v = mk(T, KV, D)
def bench(f, n=5):
    for _ in range(2): f()
    torch.cuda.synchronize(); t = time.time()
    for _ in range(n): f()
    torch.cuda.synchronize(); return (time.time() - t) / n * 1000
def tri():
    fa_triton(q, k, v, cu, cu, L, L, causal=True).sum().backward()
def ait():
    o = aiter.flash_attn_varlen_func(q, k, v, cu, cu, L, L, causal=True)
    (o[0] if isinstance(o, tuple) else o).sum().backward()
x = mk(T, hid)
W = [torch.randn(o, i, device=dev, dtype=torch.bfloat16, requires_grad=True) for o, i in [(H * D + 2 * KV * D, hid), (hid, H * D), (2 * inter, hid), (hid, inter)]]
y = torch.randn(T, H * D, device=dev, dtype=torch.bfloat16)
def gemms():
    a = x @ W[0].t(); b = y @ W[1].t(); c = x @ W[2].t(); d = c[:, :inter] @ W[3].t()
    (a.sum() + b.sum() + d.sum()).backward()
fns = {"tri": tri, "ait": ait, "gemm": gemms}
w = sys.argv[1]
if w == "check":
    o1 = fa_triton(q, k, v, cu, cu, L, L, causal=True); o2 = aiter.flash_attn_varlen_func(q, k, v, cu, cu, L, L, causal=True)
    o2 = o2[0] if isinstance(o2, tuple) else o2
    print("fwd max abs diff", (o1 - o2).abs().max().item(), flush=True)
else:
    print(w, f"{bench(fns[w]):.1f} ms fwd+bwd per layer", flush=True)
