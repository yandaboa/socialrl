import os, sys, json, time, torch
from vllm import LLM, SamplingParams
def main():
    rows = json.load(open(sys.argv[1])); out_path = sys.argv[2]
    llm = LLM(model=os.environ.get("MODEL", "Qwen/Qwen3-4B-Base"), dtype="bfloat16", enable_sleep_mode=False,
              gpu_memory_utilization=float(os.environ.get("UTIL", "0.2")), max_model_len=int(os.environ.get("MAXLEN", "3072")), enforce_eager=True)
    sp = SamplingParams(temperature=float(os.environ.get("TEMP", "0")), top_p=1.0, max_tokens=int(os.environ.get("MAXTOK", "2048")), n=int(os.environ.get("N", "1")))
    t = time.time(); outs = llm.chat([r["messages"] for r in rows], sp, use_tqdm=False); print("gen time", round(time.time() - t, 1))
    json.dump([[c.text for c in o.outputs] for o in outs], open(out_path, "w")); print("RESULT ok", len(outs))
if __name__ == "__main__":
    main()
