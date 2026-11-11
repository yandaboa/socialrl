import torch, time
from flash_attn import flash_attn_varlen_func as fa_triton
import aiter
torch.manual_seed(0)
dev="cuda"; L=1600; nseq=15; T=L*nseq; H=32; KV=8; D=128; hid=2560; inter=9728
cu=torch.arange(0,T+1,L,device=dev,dtype=torch.int32)
def mk(*s): return torch.randn(*s,device=dev,dtype=torch.bfloat16,requires_grad=True)
q=mk(T,H,D); k=mk(T,KV,D); v=mk(T,KV,D)
def bench(f,n=5):
    for _ in range(2): f()
    torch.cuda.synchronize(); t=time.time()
    for _ in range(n): f()
    torch.cuda.synchronize(); return (time.time()-t)/n*1000
def tri():
    o=fa_triton(q,k,v,cu,cu,L,L,causal=True); o.sum().backward()
def ait():
    o=aiter.flash_attn_varlen_func(q,k,v,cu,cu,L,L,causal=True); (o[0] if isinstance(o,tuple) else o).sum().backward()
o1=fa_triton(q,k,v,cu,cu,L,L,causal=True); o2=aiter.flash_attn_varlen_func(q,k,v,cu,cu,L,L,causal=True); o2=o2[0] if isinstance(o2,tuple) else o2
print("max abs diff fwd", (o1-o2).abs().max().item())
x=mk(T,hid); W=[torch.randn(o,i,device=dev,dtype=torch.bfloat16,requires_grad=True) for o,i in [(H*D+2*KV*D,hid),(hid,H*D),(2*inter,hid),(hid,inter)]]
def gemms():
    a=x@W[0].t(); b=torch.randn(T,H*D,device=dev,dtype=torch.bfloat16)@W[1].t(); c=x@W[2].t(); d=c[:,:inter]@W[3].t(); (a.sum()+b.sum()+d.sum()).backward()
print(f"per-layer fwd+bwd ms: triton FA {bench(tri):.1f}  aiter FA {bench(ait):.1f}  GEMMs {bench(gemms):.1f}")
