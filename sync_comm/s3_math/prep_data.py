"""Problem lists for the SFT stage, from the verl parquet files the RL runs already use (verl_s3/prep_data.py).

  python prep_data.py TRAIN.parquet VAL.parquet OUT_DIR [N_SFT]

Polaris-53K is split once with a fixed seed: N_SFT problems (default 8,000) are reserved for demonstration generation and
protocol evaluation (`polaris_sft.jsonl`, in a fixed shuffled order; the LAST 300 of them are never used for training data and
serve as the in-distribution protocol test `polaris_test.jsonl`), and the remaining problems form the RL training set
(`rl/train.parquet`, same row format as before). `math500_val.jsonl` / `rl/val.parquet` are the 100 MATH-500 problems of the RL evals."""
import json, os, random, sys
import pandas as pd

tr, va, out = sys.argv[1:4]; n_sft = int(sys.argv[4]) if len(sys.argv) > 4 else 8000
os.makedirs(f"{out}/rl", exist_ok=True)
d, v = pd.read_parquet(tr), pd.read_parquet(va)
order = list(range(len(d))); random.Random("s3math|split").shuffle(order)
sft, rest = order[:n_sft], sorted(order[n_sft:])
row = lambda r, src: {"id": f"{src}/{int(r['extra_info']['index'])}", "problem": r["extra_info"]["problem"], "answer": str(r["extra_info"]["answer"])}
dump = lambda rows, name: open(f"{out}/{name}", "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
rows = [row(d.iloc[i], "polaris") for i in sft]
dump(rows[:-300], "polaris_sft.jsonl"); dump(rows[-300:], "polaris_test.jsonl"); dump([row(v.iloc[i], "math500") for i in range(len(v))], "math500_val.jsonl")
d.iloc[rest].reset_index(drop=True).to_parquet(f"{out}/rl/train.parquet"); v.to_parquet(f"{out}/rl/val.parquet")
print(f"sft {len(rows) - 300}  polaris_test 300  math500_val {len(v)}  rl_train {len(rest)}")
