# Sample N responses per prompt for one (model, eval set); T=1.0, top_p=1, max 4096 tokens (same as validation).
import json, os, pickle, sys
from vllm import LLM, SamplingParams


def main():
    model, prompts_path, eval_set, n, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
    rows = [r for r in json.load(open(prompts_path)) if r["set"] == eval_set]
    llm = LLM(model=model, dtype="bfloat16", gpu_memory_utilization=0.85, max_model_len=5120, enable_prefix_caching=True,
              max_num_seqs=1024, max_num_batched_tokens=16384, seed=0,
              compilation_config={"level": 0, "cudagraph_mode": "FULL"})
    sp = SamplingParams(temperature=1.0, top_p=1.0, top_k=-1, max_tokens=4096, n=n, seed=12345)
    outs = llm.generate([{"prompt_token_ids": r["prompt_ids"]} for r in rows], sp, use_tqdm=False)
    res = [{"set": r["set"], "idx": r["idx"], "data_source": r["data_source"], "gt": r["gt"],
            "texts": [c.text for c in o.outputs], "lens": [len(c.token_ids) for c in o.outputs]} for r, o in zip(rows, outs)]
    pickle.dump(res, open(out + ".tmp", "wb"))
    os.replace(out + ".tmp", out)
    print("saved", out, len(res), "prompts x", n)


if __name__ == "__main__":
    main()
