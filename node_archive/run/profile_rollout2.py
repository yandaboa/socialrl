import os, sys, time, json
from vllm import LLM, SamplingParams
from vllm.config import CompilationConfig
def main():
    mode, batch, max_tokens = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rows = json.load(open("polaris_256.json"))
    kw = dict(model="Qwen/Qwen3-4B-Base", dtype="bfloat16", enable_sleep_mode=False, gpu_memory_utilization=float(os.environ.get("UTIL","0.6")), max_model_len=5120,
              enable_prefix_caching=True, max_num_seqs=max(batch, 256), max_num_batched_tokens=max(10240, 16384))
    if mode == "eager": kw["enforce_eager"] = True
    else: kw["compilation_config"] = CompilationConfig(level=0, cudagraph_mode="FULL")
    if os.environ.get("SPEC") == "ngram": kw["speculative_config"] = {"method": "ngram", "num_speculative_tokens": int(os.environ.get("SPEC_K", "4")), "prompt_lookup_max": 4, "prompt_lookup_min": 2}
    llm = LLM(**kw)
    n = 8 if batch >= 8 else 1
    prompts = [r["messages"] for r in rows[:max(1, batch // n)]]
    # warmup
    llm.chat(prompts[:4], SamplingParams(temperature=1.0, max_tokens=32, n=n), use_tqdm=False)
    # prefill-only
    t = time.time(); outs = llm.chat([r["messages"] for r in rows], SamplingParams(temperature=0, max_tokens=1), use_tqdm=False); pt = time.time() - t
    ptok = sum(len(o.prompt_token_ids) for o in outs)
    ign = os.environ.get("IGNORE_EOS", "0") == "1"
    sp = SamplingParams(temperature=1.0, max_tokens=max_tokens, n=n, ignore_eos=ign)
    t = time.time(); outs = llm.chat(prompts, sp, use_tqdm=False); dt = time.time() - t
    lens = sorted(len(c.token_ids) for o in outs for c in o.outputs)
    if os.environ.get("SAVE"): json.dump([[c.text for c in o.outputs] for o in outs], open(os.environ["SAVE"], "w"))
    ntok = sum(lens)
    print(f"RESULT mode={mode} spec={os.environ.get('SPEC','none')} batch={len(lens)} max_tokens={max_tokens} ignore_eos={ign}: prefill {ptok} tok in {pt:.1f}s ({ptok/pt:.0f} tok/s); "
          f"decode {ntok} tok in {dt:.1f}s = {ntok/dt:.0f} tok/s aggregate, {max(lens)/dt:.1f} steps/s (longest seq {max(lens)}), median len {lens[len(lens)//2]}, p90 {lens[int(len(lens)*0.9)]}")
if __name__ == "__main__": main()
