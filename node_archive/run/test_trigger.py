import os, sys, torch
mode = sys.argv[1]
if mode == "parquet":
    import pandas as pd; df = pd.read_parquet("/root/work/polyepo/data/math_500/test.parquet"); print("parquet rows", len(df))
elif mode == "tokenizer":
    from transformers import AutoTokenizer; tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base"); print("tok ok", len(tok))
elif mode == "tokenizer_slow":
    from transformers import AutoTokenizer; tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base", use_fast=False); print("slow tok ok")
elif mode == "warm_then_tokenizer":
    torch.zeros(1).cuda(); torch.cuda.synchronize()
    from transformers import AutoTokenizer; tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base"); print("tok ok", len(tok))
x = torch.zeros(1024, dtype=torch.int32, pin_memory=True).to("cuda"); torch.cuda.synchronize()
print("RESULT ok", mode)
