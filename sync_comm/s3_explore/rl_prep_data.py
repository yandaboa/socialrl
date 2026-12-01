"""Dataset rows for RL on the exploration task: one row = one tree spec (JSON); the agent loop builds every prompt itself.
Training trees are fresh seeds ("rl-train"), disjoint from the SFT demonstration trees and from the development / evaluation pools.
In-training validation uses the development pool: `id` (the training exit density) and `sparse` (one exit).
Usage: python rl_prep_data.py OUT_DIR --exits all [--n-train 20000] [--n-val 24] [--seed0 0] [--extra JSON merged into every spec]"""
import argparse, json, os
import pandas as pd
from tree_env import tree_seed

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--exits", default="all"); ap.add_argument("--n-train", type=int, default=20000); ap.add_argument("--n-val", type=int, default=24)
ap.add_argument("--seed0", type=int, default=0); ap.add_argument("--depth", type=int, default=2); ap.add_argument("--extra", default="")
a = ap.parse_args()
ex = a.exits if a.exits == "all" else int(a.exits)
extra = json.loads(a.extra) if a.extra else {}


def row(spec, split, i):
    return {"data_source": f"s3x/{split}", "prompt": [{"role": "user", "content": f"tree {spec['seed']}"}], "agent_name": "s3x_team", "ability": "explore",
            "reward_model": {"style": "rule", "ground_truth": ""}, "extra_info": {"spec": json.dumps(spec), "split": split, "index": i}}


os.makedirs(a.out, exist_ok=True)
tr = [row({"seed": f"s3x/d{a.depth}/rl-train/{a.seed0 + i:07d}", "d": a.depth, "exits": ex, **extra}, "train", i) for i in range(a.n_train)]
va = [row({"seed": tree_seed(a.depth, "dev", i), "d": a.depth, "exits": e, **extra, **x}, split, i) for split, e, x in (("id", ex, {}), ("sparse", 1, {})) + tuple((s, e, x) for s, e, x in extra.get("val_splits", [])) for i in range(a.n_val)]
pd.DataFrame(tr).to_parquet(f"{a.out}/train.parquet"); pd.DataFrame(va).to_parquet(f"{a.out}/val.parquet")
json.dump(dict(exits=ex, depth=a.depth, n_train=len(tr), n_val=len(va), extra=extra), open(f"{a.out}/meta.json", "w"))
print(len(tr), len(va))
