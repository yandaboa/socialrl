import sys, time, torch
from flash_attn import flash_attn_varlen_func as fa_triton
import aiter
dev="cuda"
def run_case(nseq, L, H=32, KV=8, D=128, timing=True, ref=False):
    T=L*nseq
    cu=torch.arange(0,T+1,L,device=dev,dtype=torch.int32)
    torch.manual_seed(0)
    q0=torch.randn(T,H,D,device=dev,dtype=torch.bfloat16); k0=torch.randn(T,KV,D,device=dev,dtype=torch.bfloat16); v0=torch.randn(T,KV,D,device=dev,dtype=torch.bfloat16)
    do=torch.randn(T,H,D,device=dev,dtype=torch.bfloat16)
    def grads(f):
        q,k,v=[x.clone().requires_grad_() for x in (q0,k0,v0)]
        o=f(q,k,v); o.backward(do); return o.detach(),q.grad,k.grad,v.grad
    fa_t=lambda q,k,v: fa_triton(q,k,v,cu,cu,L,L,causal=True)
    fa_a=lambda q,k,v: aiter.flash_attn_varlen_func(q,k,v,cu,cu,L,L,causal=True,return_lse=True)[0]
    rt=grads(fa_t); ra=grads(fa_a)
    names=["o","dq","dk","dv"]
    def rel(a,b): return ((a.float()-b.float()).norm()/b.float().norm()).item()
    print(f"[{nseq}x{L}] aiter vs triton:", " ".join(f"{n} rel={rel(a,b):.2e} maxabs={(a.float()-b.float()).abs().max().item():.3f}" for n,a,b in zip(names,ra,rt)), flush=True)
    if ref:
        def tref(q,k,v):
            outs=[]
            for i in range(nseq):
                s=slice(i*L,(i+1)*L)
                qq=q[s].float().transpose(0,1); kk=k[s].float().transpose(0,1).repeat_interleave(H//KV,0); vv=v[s].float().transpose(0,1).repeat_interleave(H//KV,0)
                outs.append(torch.nn.functional.scaled_dot_product_attention(qq,kk,vv,is_causal=True).transpose(0,1))
            return torch.cat(outs)
        r32=grads(tref)
        print(f"[{nseq}x{L}] aiter vs fp32:", " ".join(f"{n} rel={rel(a,b):.2e}" for n,a,b in zip(names,ra,r32)), flush=True)
        print(f"[{nseq}x{L}] triton vs fp32:", " ".join(f"{n} rel={rel(a,b):.2e}" for n,a,b in zip(names,rt,r32)), flush=True)
    if timing:
        q,k,v=[x.clone().requires_grad_() for x in (q0,k0,v0)]
        def bench(f,n=10):
            for _ in range(3): f()
            torch.cuda.synchronize(); ts=[]
            for _ in range(n):
                t=time.time(); f(); torch.cuda.synchronize(); ts.append((time.time()-t)*1000)
            ts.sort(); return ts[0], ts[len(ts)//2]
        for nm,f in (("triton",fa_t),("aiter",fa_a)):
            fb=bench(lambda: f(q,k,v).backward(do))
            with torch.no_grad(): ff=bench(lambda: f(q,k,v))
            print(f"[{nseq}x{L}] {nm}: fwd+bwd min/med {fb[0]:.2f}/{fb[1]:.2f} ms  fwd-only {ff[0]:.2f}/{ff[1]:.2f} ms", flush=True)
mode=sys.argv[1] if len(sys.argv)>1 else "all"
if mode in ("small","all"): run_case(3,256,timing=False,ref=True); run_case(2,1000,timing=False,ref=True)
if mode=="all": run_case(15,1600); run_case(24,1000)
