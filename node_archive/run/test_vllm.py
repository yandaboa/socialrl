import os, time, torch
import vllm
from vllm import LLM, SamplingParams
def main():
    print("vllm", vllm.__version__)
    t=time.time()
    llm = LLM(model=os.environ.get("MODEL","Qwen/Qwen3-1.7B-Base"), enable_sleep_mode=(os.environ.get("SLEEP","1")=="1"), dtype="bfloat16", gpu_memory_utilization=0.3,
              max_model_len=4096, enforce_eager=True, disable_custom_all_reduce=True, enable_prefix_caching=True)
    print("init", round(time.time()-t,1), "s")
    sp = SamplingParams(temperature=1.0, max_tokens=256, n=4)
    t=time.time()
    outs = llm.generate(["Solve: What is 17*23? Show your work.", "Compute the sum of the first 10 primes."]*32, sp)
    ntok = sum(len(o.outputs[i].token_ids) for o in outs for i in range(4))
    print("gen", round(time.time()-t,1), "s; tokens", ntok, "tok/s", round(ntok/(time.time()-t)))
    print(outs[0].outputs[0].text[:300])
    torch.cuda.empty_cache(); print("alloc before sleep GB", torch.cuda.memory_allocated()/2**30)
    if os.environ.get("SLEEP","1")=="1": llm.sleep(level=1); torch.cuda.empty_cache(); print("after sleep GB", torch.cuda.memory_allocated()/2**30)
    if os.environ.get("SLEEP","1")=="1": llm.wake_up(); print("after wake GB", torch.cuda.memory_allocated()/2**30)
    outs = llm.generate(["Paris is"], SamplingParams(max_tokens=16))
    print("after wake:", outs[0].outputs[0].text)
    import xgrammar; print("xgrammar ok")


if __name__ == '__main__':
    main()
