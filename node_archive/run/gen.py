# Sample responses with vLLM and record decode-time logprobs (sampled token + top-20).
import json, os, pickle, sys
from vllm import LLM, SamplingParams


def main():
    model, out, eager = sys.argv[1], sys.argv[2], os.environ.get("EAGER", "1") == "1"
    rows = json.load(open("/root/work/run/polaris_256.json"))[:64]
    kw = dict(model=model, dtype="bfloat16", gpu_memory_utilization=0.25, max_model_len=5120, enable_prefix_caching=False, seed=0)
    if eager:
        kw["enforce_eager"] = True
    else:
        kw["compilation_config"] = {"level": 0, "cudagraph_mode": "FULL"}
    llm = LLM(**kw)
    sp = SamplingParams(temperature=1.0, max_tokens=4096, n=4, logprobs=20, seed=1234)
    res = []
    for r, o in zip(rows, llm.chat([r["messages"] for r in rows], sp, use_tqdm=False)):
        for c in o.outputs:
            lp = [d[t].logprob for t, d in zip(c.token_ids, c.logprobs)]
            top = [{k: v.logprob for k, v in d.items()} for d in c.logprobs]
            res.append({"prompt": list(o.prompt_token_ids), "resp": list(c.token_ids), "lp": lp, "top": top})
    pickle.dump(res, open(out, "wb"))
    print("saved", len(res), "samples, mean len", sum(len(x["resp"]) for x in res) / len(res))


if __name__ == "__main__":
    main()
