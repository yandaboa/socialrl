import sys, time, torch
from transformers import AutoModelForImageTextToText
blas = sys.argv[1] if len(sys.argv) > 1 else None
if blas:
    torch.backends.cuda.preferred_blas_library(blas)
m = AutoModelForImageTextToText.from_pretrained("Qwen/Qwen3.5-4B", dtype=torch.bfloat16).cuda()
m.gradient_checkpointing_enable(); m.config.use_cache = False; m.train()
la = m.model.language_model.layers[0].linear_attn; print("linear attn:", type(la).__name__, {k: (getattr(v, "__module__", None) or str(v)[:40]) for k, v in vars(la).items() if not k.startswith("_") and callable(v)}, flush=True)
def run(b, L, bwd=True):
    ids = torch.randint(0, 200000, (b, L)).cuda()
    torch.cuda.synchronize(); t0 = time.time()
    ctx = torch.enable_grad() if bwd else torch.no_grad()
    with ctx, torch.autocast("cuda", dtype=torch.bfloat16):
        h = m.model(input_ids=ids).last_hidden_state
        lp = 0
        for s in range(0, L - 1, 1024):
            logits = m.lm_head(h[:, s:s + 1024]).float()
            lp = lp + torch.log_softmax(logits, -1).gather(-1, ids[:, s + 1:s + 1025, None]).sum()
        if bwd: lp.backward()
    torch.cuda.synchronize(); dt = time.time() - t0; m.zero_grad(set_to_none=True)
    print(f"blas={blas} b={b} L={L} bwd={bwd}: {dt:.2f}s  {b*L/dt:.0f} tok/s  peak {torch.cuda.max_memory_allocated()/2**30:.1f} GiB", flush=True)
run(1, 2048); run(1, 4096); run(1, 4096); run(1, 4096, bwd=False); run(4, 4096); run(8, 2048)
