import sys, json, pandas as pd
df = pd.read_parquet(sys.argv[1]); lim = int(sys.argv[3]) if len(sys.argv) > 3 else 0
if lim: df = df.iloc[:lim]
rows = [{"messages": [dict(m) for m in r.prompt], "gt": r.reward_model["ground_truth"], "ds": r.data_source} for r in df.itertuples()]
json.dump(rows, open(sys.argv[2], "w")); print("wrote", len(rows))
