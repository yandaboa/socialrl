import re, json, glob
LOGS="/root/work/logs"
def clean(t): return re.sub(r"\(TaskRunner pid=\d+\) ","",re.sub(r"\x1b\[[0-9;]*m","",t))
out={}
for exp in ["polyepo_qwen3_4b","polyepo_qwen3_4b_noaiter","drgrpo_qwen3_4b"]:
    files=sorted(glob.glob(f"{LOGS}/train_{exp}.restart*.log"))+[f"{LOGS}/train_{exp}.log"]
    txt="".join(clean(open(f,errors="replace").read()) for f in files)
    res={}
    for m in re.finditer(r"step:(\d+) - (.*)",txt):
        line=m.group(2)
        if "val-aux" not in line: continue
        d={}
        for mm in re.finditer(r"mean_accuracies/([A-Za-z0-9_./-]+?)/reward/mean@16:([0-9.]+)",line): d.setdefault(mm.group(1),{})[1]=float(mm.group(2))
        for mm in re.finditer(r"(?:val-aux|pass@16_accuracies)/([A-Za-z0-9_./-]+?)/reward/best@(\d+)/mean:([0-9.]+)",line): d.setdefault(mm.group(1),{})[int(mm.group(2))]=float(mm.group(3))
        res[int(m.group(1))]=d
    out[exp]=res
# baseline from pprint dict
b=clean(open(f"{LOGS}/train_baseline_val.log",errors="replace").read()).replace("\n","")
d={}
for mm in re.finditer(r"'mean_accuracies/([A-Za-z0-9_./-]+?)/reward/mean@16':[\s\"']*(?:np\.float64\()?([0-9.]+)",b): d.setdefault(mm.group(1),{})[1]=float(mm.group(2))
for mm in re.finditer(r"'(?:val-aux|pass@16_accuracies)/([A-Za-z0-9_./-]+?)/reward/best@(\d+)/mean':[\s\"']*(?:np\.float64\()?([0-9.]+)",b): d.setdefault(mm.group(1),{})[int(mm.group(2))]=float(mm.group(3))
out["baseline"]={0:d}
print(json.dumps(out))
