"""Single-GPU microbenchmark of the verl actor path for Qwen3.5-4B on a packed (remove-padding) micro-batch.

Mirrors what verl's FSDP engine runs per micro-batch: monkey-patched Qwen3_5ForConditionalGeneration forward with
input_ids (1, T), position_ids, cu_seqlens; bf16 compute; log-probs of the next token.
  python bench_actor.py --tokens 32768 --seqlen 6144 [--ckpt] [--fused] [--profile] [--variant baseline]
Variants are applied as monkey patches in this file (see VARIANTS) so each can be A/B'd against verl's stock path.
"""
import argparse, glob, os, time
import torch, torch.nn.functional as F

ap = argparse.ArgumentParser()
ap.add_argument("--tokens", type=int, default=32768)
ap.add_argument("--seqlen", type=int, default=6144)
ap.add_argument("--ckpt", action="store_true", help="gradient checkpointing (verl default)")
ap.add_argument("--fused", action="store_true", help="fused linear+logprob (no full-vocab logits)")
ap.add_argument("--mode", choices=["fwd", "fwdbwd"], default="fwdbwd")
ap.add_argument("--iters", type=int, default=3)
ap.add_argument("--profile", action="store_true")
ap.add_argument("--dump", default=None, help="save log-probs of one forward to this file")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--attn", default="flash_attention_2")
ap.add_argument("--conv", choices=["loop", "fla"], default="loop", help="GDN short conv: verl per-sequence loop | fla varlen kernel")
ap.add_argument("--aiter", action="store_true", help="route flash_attn varlen calls to aiter")
args = ap.parse_args()

from transformers import AutoConfig, AutoModelForImageTextToText
from verl.models.transformers.monkey_patch import apply_monkey_patch

if args.aiter:
    import aiter, flash_attn, flash_attn.flash_attn_interface as fai, transformers.modeling_flash_attention_utils as mfa

    def varlen(q, k, v, cu_seqlens_q, cu_seqlens_k, max_seqlen_q, max_seqlen_k, dropout_p=0.0, softmax_scale=None, causal=False, **kw):
        out = aiter.flash_attn_varlen_func(q, k, v, cu_seqlens_q, cu_seqlens_k, max_seqlen_q, max_seqlen_k, dropout_p=dropout_p, softmax_scale=softmax_scale,
                                           causal=causal, return_lse=True)
        return out[0] if isinstance(out, tuple) else out
    flash_attn.flash_attn_varlen_func = fai.flash_attn_varlen_func = varlen
    mfa._loaded_implementation = None     # force transformers to re-import (and pick up the patched function)

path = glob.glob("/workspace/hf_cache/hub/models--Qwen--Qwen3.5-4B/snapshots/*")[0]
cfg = AutoConfig.from_pretrained(path)
cfg._attn_implementation = args.attn
model = AutoModelForImageTextToText.from_pretrained(path, config=cfg, dtype=torch.bfloat16, attn_implementation=args.attn).cuda()
apply_monkey_patch(model, use_remove_padding=True, use_fused_kernels=args.fused, fused_kernels_backend="triton" if args.fused else None)

if args.conv == "fla":
    import verl.models.transformers.qwen3_5 as vq
    from fla.modules.convolution import causal_conv1d as fla_conv

    def packed_conv(self, mixed_qkv, cu_seqlens, cu_seqlens_cpu=None):
        # mixed_qkv: (1, C, T) -> fla wants (B, T, C)
        y, _ = fla_conv(x=mixed_qkv.transpose(1, 2), weight=self.conv1d.weight.squeeze(1), bias=self.conv1d.bias,
                        activation="silu", cu_seqlens=cu_seqlens)
        return y.transpose(1, 2)
    vq._packed_causal_conv1d_fallback = packed_conv

if args.ckpt:
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
model.config.use_cache = False
model.train(args.mode == "fwdbwd")

lens = []
while sum(lens) < args.tokens:
    lens.append(min(args.seqlen, args.tokens - sum(lens)))
T = sum(lens)
torch.manual_seed(args.seed)
ids = torch.randint(0, 150000, (1, T), device="cuda")
pos = torch.cat([torch.arange(n, device="cuda") for n in lens])[None]
cu = torch.tensor([0] + list(torch.tensor(lens).cumsum(0)), device="cuda", dtype=torch.int32)
pos4 = pos[None].expand(4, 1, T)   # text-only mrope position ids as verl builds them (t, h, w all equal + text row)


def step():
    kw = dict(input_ids=ids, position_ids=pos4, use_cache=False, cu_seqlens=cu.long(), cu_seqlens_cpu=cu.long().cpu())
    if args.fused:
        out = model(**kw, temperature=1.0)
        lp = out.log_probs
    else:
        out = model(**kw)
        logits = out.logits.squeeze(0).float()
        lp = torch.log_softmax(logits, -1).gather(-1, torch.roll(ids, -1, -1).squeeze(0)[:, None]).squeeze(-1)
    if args.mode == "fwdbwd":
        (-lp.mean()).backward()
    return lp


ctx = torch.no_grad() if args.mode == "fwd" else torch.enable_grad()
with ctx:
    step(); torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    for _ in range(args.iters):
        step()
    torch.cuda.synchronize()
    dt = (time.time() - t0) / args.iters
print(f"RESULT mode={args.mode} tokens={T} seqlen={args.seqlen} ckpt={args.ckpt} fused={args.fused} conv={args.conv} aiter={args.aiter} attn={args.attn} "
      f"time={dt:.2f}s tok/s={T / dt:.0f} peak_mem={torch.cuda.max_memory_allocated() / 2**30:.1f}GB", flush=True)

if args.dump:
    with torch.no_grad():
        torch.save(step().float().cpu(), args.dump)

if args.profile:
    from torch.profiler import profile, ProfilerActivity
    with ctx, profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        step(); torch.cuda.synchronize()
    print(prof.key_averages().table(sort_by="cuda_time_total", row_limit=30, max_name_column_width=70))
