"""Dataset rows for the maze task: one row = one maze spec (JSON). The agent loop builds every prompt itself from the spec;
`prompt` only feeds verl's dataset code.
Usage: python prep_graph_data.py OUT_DIR --exp A|B --setting sparse|medium|dense|full [--n-train 40000] [--n-val 64] [--think] [--math-params JSON]"""
import argparse, json, os
import pandas as pd
from specs import train_spec, val_specs

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--exp", default="A"); ap.add_argument("--setting", default="full"); ap.add_argument("--n-train", type=int, default=40000)
ap.add_argument("--n-val", type=int, default=64); ap.add_argument("--think", action="store_true"); ap.add_argument("--math-params", default=""); ap.add_argument("--seed0", type=int, default=0)
a = ap.parse_args()
kw = dict(think=a.think, math_params=json.loads(a.math_params) if a.math_params else None)


def row(spec, split, i):
    return {"data_source": f"graph{a.exp}/{split}", "prompt": [{"role": "user", "content": f"maze {spec['seed']}"}], "agent_name": "graph_team", "ability": "graph",
            "reward_model": {"style": "rule", "ground_truth": ""}, "extra_info": {"spec": json.dumps(spec), "split": split, "index": i}}


os.makedirs(a.out, exist_ok=True)
tr = [row(train_spec(a.exp, a.setting, a.seed0 + i, **kw), "train", i) for i in range(a.n_train)]
va = [row(spec, split, i) for i, (split, spec) in enumerate(val_specs(a.exp, a.n_val, **kw))]
pd.DataFrame(tr).to_parquet(f"{a.out}/train.parquet"); pd.DataFrame(va).to_parquet(f"{a.out}/val.parquet")
json.dump(dict(exp=a.exp, setting=a.setting, n_train=len(tr), n_val=len(va), think=a.think, math_params=kw["math_params"]), open(f"{a.out}/meta.json", "w"))
print(len(tr), len(va))
