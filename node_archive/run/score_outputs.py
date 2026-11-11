import sys, json
import verl.utils.reward_score as rs
rows = json.load(open(sys.argv[1])); outs = json.load(open(sys.argv[2]))
per = []
for r, o in zip(rows, outs):
    s = [rs.default_compute_score(r["ds"], t, r["gt"]) for t in o]; s = [x["score"] if isinstance(x, dict) else x for x in s]
    per.append(sum(s) / len(s))
print(f"accuracy = {sum(per)/len(per):.4f} over {len(per)} prompts (n={len(outs[0])})"); print("per-prompt:", per)
