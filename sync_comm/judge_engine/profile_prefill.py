"""Single-GPU prefill throughput + kernel-time breakdown for one judge config.
usage: python prof.py TAG MODEL [QUANT]   (run with HIP_VISIBLE_DEVICES set)"""
import os, sys, json, glob, random, time, re, collections
os.environ["VLLM_ENABLE_V1_MULTIPROCESSING"] = "0"   # engine in-process so torch.profiler sees the kernels
os.environ.setdefault("VLLM_ROCM_USE_AITER", "1")
TAG, MODEL = sys.argv[1], sys.argv[2]; QUANT = sys.argv[3] if len(sys.argv) > 3 else None
src = open("sync_comm/judge_engine/burst_bench.py").read().split("async def main")[0]
ns = {"__file__": os.path.abspath("sync_comm/judge_engine/burst_bench.py")}; exec(src, ns)
from vllm import LLM, SamplingParams
from vllm._aiter_ops import rocm_aiter_ops as _ops
_P = os.environ.get("PATCH", "")
if "ck_blockscale" in _P:   # FP8 128x128 blockscale: use aiter CK kernel instead of the "tuned" Triton one
    _ops.is_triton_gemm_w8a8_tuned = staticmethod(lambda n, k: False)
if "asm_fp4" in _P:         # MXFP4: allow the asm a4w4 GEMM for every shape
    _ops.is_asm_fp4_gemm_tuned = staticmethod(lambda *a, **k: True)
    _ops.is_triton_gemm_afp4wfp4_presh_ws_tuned = staticmethod(lambda *a, **k: True)
print("PATCH", _P, flush=True)
import torch
fs = sorted(glob.glob("sync_comm/results/s3base_who/samples/train_step*.json")); random.Random(2).shuffle(fs)
msgs = [[{"role": "user", "content": ns["build"](json.load(open(f)))[0]}] for f in fs[:120]]
kw = dict(model=MODEL, max_model_len=24576, kv_cache_dtype="fp8", enable_prefix_caching=False, max_num_batched_tokens=int(os.environ.get("CHUNK", 16384)),
          max_num_seqs=256, gpu_memory_utilization=0.9, limit_mm_per_prompt={"image": 0, "video": 0}, attention_backend="ROCM_AITER_UNIFIED_ATTN", generation_config="vllm")
if QUANT: kw["quantization"] = QUANT
llm = LLM(**kw)
sp = SamplingParams(max_tokens=1, temperature=0)
ck = {"enable_thinking": False}
llm.chat(msgs[:8], sp, chat_template_kwargs=ck, use_tqdm=False)          # warm-up
t0 = time.time(); outs = llm.chat(msgs[8:72], sp, chat_template_kwargs=ck, use_tqdm=False); w = time.time() - t0
ntok = sum(len(o.prompt_token_ids) for o in outs)
res = dict(patch=_P, chunk=kw["max_num_batched_tokens"], tag=TAG, model=MODEL, quant=QUANT, prefill_tok_s=round(ntok / w), tokens=ntok, secs=round(w, 1))
print("THROUGHPUT", json.dumps(res), flush=True)
from torch.profiler import profile, ProfilerActivity
with profile(activities=[ProfilerActivity.CUDA]) as prof:
    llm.chat(msgs[72:88], sp, chat_template_kwargs=ck, use_tqdm=False)
ev = collections.Counter(); cnt = collections.Counter()
for e in prof.key_averages():
    t = getattr(e, "device_time_total", None) or getattr(e, "cuda_time_total", 0)
    if t and e.key: ev[e.key] += t; cnt[e.key] += e.count
tot = sum(ev.values())
def cls(k):
    k2 = k.lower()
    if re.search(r"chunk|gated_delta|recurrent|solve_tril|cumsum|l2norm|fla|causal_conv|conv1d|kkt|wy_|fwd_h|fwd_o|delta", k2): return "gdn"
    if re.search(r"attn|attention|flash|paged|unified|fmha|mha", k2): return "attention"
    if re.search(r"gemm|cijk|matmul|hipblaslt|wvsplit|mfma|w8a8|blockscale|scaled_mm|mxfp4|f4gemm|gemm_a", k2): return "gemm"
    if re.search(r"quant|fp8|per_token|dynamic", k2): return "act-quant"
    if re.search(r"norm|silu|act_and_mul|rotary|rope|gate|elementwise|vectorized|copy|cat|fill", k2): return "elementwise/norm"
    return "other"
by = collections.Counter()
for k, t in ev.items(): by[cls(k)] += t
res["breakdown_pct"] = {k: round(100 * v / tot, 1) for k, v in by.most_common()}
res["top_kernels"] = [(k[:110], round(100 * t / tot, 1), cnt[k]) for k, t in ev.most_common(18)]
print("PROFILE", json.dumps(res), flush=True)
json.dump(res, open(f"res/prof_{TAG}.json", "w"), indent=1)
