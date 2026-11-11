import json, sys
sys.path.insert(0, "/root/work/run")
import make_results as mr
out = {}
base = mr.val_blocks(mr.clean(open(f"{mr.LOGS}/train_baseline_val.log", errors="replace").read()))
for exp in ["polyepo_qwen3_4b", "polyepo_qwen3_4b_noaiter", "drgrpo_qwen3_4b"]:
    txt = mr.read_exp(exp)
    out[exp] = {"val": [(0, base[0][1])] + mr.val_blocks(txt), "train": mr.train_rows(txt)}
print(json.dumps(out))
