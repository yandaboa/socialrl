"""Build RESULTS.md from the verl console logs (handles watchdog restart log copies)."""
import re, glob, os, sys
LOGS = "/root/work/logs"
def clean(t): return re.sub(r"\(TaskRunner pid=\d+\) ", "", re.sub(r"\x1b\[[0-9;]*m", "", t))
def read_exp(exp):
    files = sorted(glob.glob(f"{LOGS}/train_{exp}.restart*.log"), key=lambda f: int(re.search(r"restart(\d+)", f).group(1))) + [f"{LOGS}/train_{exp}.log"]
    return "".join(clean(open(f, errors="replace").read()) for f in files if os.path.exists(f))
def val_blocks(txt):
    out = []
    for ch in txt.split("validation generation end")[1:]:
        m = re.search(r"validation_num_examples/all", ch)
        if not m: continue
        body = ch[:m.end() + 3000].replace("\n", "")
        nxt = re.search(r"step:(\d+) ", ch[m.end():]); after = int(nxt.group(1)) - 1 if nxt else None
        rows = {}
        for mm in re.finditer(r"'mean_accuracies/([A-Za-z0-9_./-]+?)/reward/mean@(\d+)':[\s\"']*(?:np\.float64\()?([0-9]\.[0-9]+|[01])", body):
            ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"mean@{n}"] = float(v)
        for mm in re.finditer(r"'pass@\d+_accuracies/([A-Za-z0-9_./-]+?)/reward/best@(\d+)/mean':[\s\"']*(?:np\.float64\()?([0-9]\.[0-9]+|[01])", body):
            ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"pass@{n}"] = float(v)
        for mm in re.finditer(r"'validation_majority_vote_accuracy/([A-Za-z0-9_./-]+?)/majority@(\d+)':[\s\"']*([0-9]\.[0-9]+|[01])", body):
            ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"majority@{n}"] = float(v)
        out.append((after, rows))
    # validation metrics logged inline on a "step:N - ..." line (validation during training)
    seen = {}
    for m in re.finditer(r"step:(\d+) - (.*)", txt):
        line = m.group(2)
        if "mean_accuracies/" not in line: continue
        rows = {}
        for mm in re.finditer(r"mean_accuracies/([A-Za-z0-9_./-]+?)/reward/mean@(\d+):([0-9.]+)", line):
            ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"mean@{n}"] = float(v)
        for mm in re.finditer(r"pass@\d+_accuracies/([A-Za-z0-9_./-]+?)/reward/best@(\d+)/mean:([0-9.]+)", line):
            ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"pass@{n}"] = float(v)
        for mm in re.finditer(r"validation_majority_vote_accuracy/([A-Za-z0-9_./-]+?)/majority@(\d+):([0-9.]+)", line):
            ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"majority@{n}"] = float(v)
        seen[int(m.group(1))] = rows
    out = [b for b in out if b[1]] + sorted(seen.items())
    return out
def train_rows(txt):
    keys = ["critic/score/mean", "response_length/mean", "actor/entropy", "clusters/avg_unique_clusters_across_prompts", "diversity/avg_of_set_avg_scores", "training_logs/grpo_prompt_success_rate", "timing_s/step", "timing_s/adv"]
    rows = {}
    for m in re.finditer(r"step:(\d+) - (.*)", txt):
        d = {}
        for k in keys:
            mm = re.search(re.escape(k) + r":(-?[0-9.]+)", m.group(2))
            if mm: d[k] = float(mm.group(1))
        rows[int(m.group(1))] = d  # later duplicates (after resume) overwrite
    return rows
DS = {"DigitalLearningGmbH/MATH-lighteval": "MATH-500", "aime25": "AIME25", "beyondaime": "BeyondAIME", "minerva": "Minerva"}
def val_table(blocks, label):
    lines = [f"| {label} step | " + " | ".join(f"{n} mean@16 / maj@16 / pass@16" for n in DS.values()) + " |", "|---|" + "---|" * len(DS)]
    for after, rows in blocks:
        cells = []
        for k in DS:
            r = rows.get(k, {}); cells.append(f"{r.get('mean@16', float('nan')):.3f} / {r.get('majority@16', float('nan')):.3f} / {r.get('pass@16', float('nan')):.3f}")
        lines.append(f"| {after if after is not None else 'last'} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
md = ["# Results (auto-generated from logs)\n", "Validation: temperature 1.0, n=16 samples per problem; mean@16 = average accuracy, maj@16 = majority-vote accuracy, pass@16 = best-of-16.\n"]
base = val_blocks(clean(open(f"{LOGS}/train_baseline_val.log", errors="replace").read()))
md.append("## Baseline: Qwen3-4B-Base before training\n"); md.append(val_table([(0, base[0][1])] if base else [], "baseline")); md.append("")
for exp, name in [("polyepo_qwen3_4b", "Poly-EPO (aiter run, degraded after ~400)"), ("polyepo_qwen3_4b_noaiter", "Poly-EPO rerun from 350, no aiter"), ("drgrpo_qwen3_4b", "Dr.GRPO")]:
    txt = read_exp(exp)
    if not txt: continue
    blocks = val_blocks(txt); tr = train_rows(txt)
    md.append(f"## {name} (`{exp}`)\n")
    md.append(f"Training steps logged: {len(tr)} (last step {max(tr) if tr else 0}).\n")
    if blocks: md.append(val_table(blocks, name)); md.append("")
    md.append("Training curve (every 5th step; score = mean reward of the 128x8 rollouts, success rate = fraction of prompts with at least one correct sample):\n")
    md.append("| step | score mean | prompt success rate | resp len | entropy | unique clusters/prompt | set diversity | step time s |"); md.append("|---|---|---|---|---|---|---|---|")
    for s in sorted(tr):
        if s % 5 == 0 or s == 1 or s == max(tr):
            d = tr[s]; g = lambda k: d.get(k, float("nan"))
            md.append(f"| {s} | {g('critic/score/mean'):.3f} | {g('training_logs/grpo_prompt_success_rate'):.3f} | {g('response_length/mean'):.0f} | {g('actor/entropy'):.1f} | {g('clusters/avg_unique_clusters_across_prompts'):.2f} | {g('diversity/avg_of_set_avg_scores'):.3f} | {g('timing_s/step'):.0f} |")
    md.append("")
open("/root/work/RESULTS.md", "w").write("\n".join(md)); print("\n".join(md))
