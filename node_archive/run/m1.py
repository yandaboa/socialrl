import os, sys, time, json
import pandas as pd
import importlib
for mod in os.environ.get("PRE", "").split(","):
    if mod: importlib.import_module(mod)
from vllm import LLM, SamplingParams
from transformers import AutoTokenizer
import torch
for mod in os.environ.get("POST", "").split(","):
    if mod: importlib.import_module(mod)
def main():
    llm = LLM(model="Qwen/Qwen3-1.7B-Base", enable_sleep_mode=False, dtype="bfloat16", gpu_memory_utilization=float(os.environ.get("UTIL","0.3")), enable_prefix_caching=True,
              max_model_len=int(os.environ.get("MAXLEN","2048")), enforce_eager=True)
    print("RESULT ok:", llm.generate(["Paris is"], SamplingParams(max_tokens=8))[0].outputs[0].text)
if __name__ == "__main__":
    main()
