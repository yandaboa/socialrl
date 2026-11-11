import os, time, json, sys
from vllm import LLM, SamplingParams
from vllm.config import CompilationConfig
def main():
    mode = sys.argv[1]
    kw = dict(model="Qwen/Qwen3-4B-Base", dtype="bfloat16", enable_sleep_mode=False, gpu_memory_utilization=0.4, max_model_len=5120, enable_prefix_caching=True)
    if mode == "eager": kw["enforce_eager"] = True
    else: kw["compilation_config"] = CompilationConfig(level=0, cudagraph_mode="FULL")
    t = time.time(); llm = LLM(**kw); print(mode, "init", round(time.time()-t,1))
    rows = json.load(open("math500_40.json"))
    sp = SamplingParams(temperature=1.0, max_tokens=2048, n=8)
    t = time.time(); outs = llm.chat([r["messages"] for r in rows]*3, sp, use_tqdm=False)
    ntok = sum(len(c.token_ids) for o in outs for c in o.outputs); dt = time.time()-t
    print(f"RESULT {mode}: {len(outs)*8} seqs, {ntok} tokens, {dt:.1f}s, {ntok/dt:.0f} tok/s")
if __name__ == "__main__": main()
