import re, sys
txt = open(sys.argv[1], errors="replace").read()
txt = re.sub(r"\x1b\[[0-9;]*m", "", txt); txt = re.sub(r"\(TaskRunner pid=\d+\) ", "", txt)
chunks = txt.split("validation generation end")[1:]
for ch in chunks:
    m = re.search(r"validation_num_examples/all", ch)
    if not m: continue
    body = ch[:m.end() + 3000].replace("\n", "")
    step = re.search(r"step:(\d+) ", ch[m.end():m.end() + 500000])
    rows = {}
    for mm in re.finditer(r"'(val-core/([A-Za-z0-9_./-]+?)/reward/(mean|maj|best)@(\d+)(?:/mean)?)':[\s\"']*([0-9]\.[0-9]+|[01])", body):
        _, ds, kind, n, v = mm.groups(); rows.setdefault(ds, {})[f"{kind}@{n}"] = float(v)
    for mm in re.finditer(r"'mean_accuracies/([A-Za-z0-9_./-]+?)/reward/mean@(\d+)':[\s\"']*(?:np\.float64\()?([0-9]\.[0-9]+|[01])", body):
        ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"mean@{n}"] = float(v)
    for mm in re.finditer(r"'pass@\d+_accuracies/([A-Za-z0-9_./-]+?)/reward/best@(\d+)/mean':[\s\"']*(?:np\.float64\()?([0-9]\.[0-9]+|[01])", body):
        ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"pass@{n}"] = float(v)
    for mm in re.finditer(r"'validation_majority_vote_accuracy/([A-Za-z0-9_./-]+?)/majority@(\d+)':[\s\"']*([0-9]\.[0-9]+|[01])", body):
        ds, n, v = mm.groups(); rows.setdefault(ds, {})[f"majority@{n}"] = float(v)
    print(f"--- validation (next training step: {step.group(1) if step else 'end'})")
    for ds, d in rows.items(): print(f"  {ds:40s} " + "  ".join(f"{k}={v:.4f}" for k, v in sorted(d.items())))
