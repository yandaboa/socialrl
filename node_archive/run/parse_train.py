import re, sys
txt = open(sys.argv[1], errors="replace").read(); txt = re.sub(r"\x1b\[[0-9;]*m", "", txt)
keys = ["critic/score/mean", "response_length/mean", "response_length/clip_ratio", "actor/entropy", "actor/pg_loss", "actor/grad_norm",
        "clusters/avg_unique_clusters_across_prompts", "diversity/avg_of_set_avg_scores", "training_logs/grpo_prompt_success_rate",
        "timing_s/step", "timing_s/gen", "timing_s/adv", "timing_s/update_actor"]
print("step " + " ".join(k.split("/")[-1][:14].rjust(14) for k in keys))
for m in re.finditer(r"step:(\d+) - (.*)", txt):
    step, rest = m.group(1), m.group(2)
    vals = []
    for k in keys:
        mm = re.search(re.escape(k) + r":(-?[0-9.]+)", rest); vals.append(f"{float(mm.group(1)):14.4f}" if mm else " " * 14)
    print(step.rjust(4) + " " + " ".join(vals))
