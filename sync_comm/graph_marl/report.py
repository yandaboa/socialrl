"""Result tables (markdown) for a set of maze runs, from the synced results directory.
For each run it uses the large final eval (RUN/final_eval, written by ops/final_eval.sh) when there is one, otherwise the run's last
in-training eval (64 or 48 mazes per split), and says which. Adds the pretrained model and the scripted reference teams.
Usage: python report.py A|B RESULTS_DIR "label=RUN_DIR_NAME" ...   e.g. python report.py A ../results/graph_marl "poly @ 9/9=A_full_poly_s1" """
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import analyze, analyze_final
from specs import EXPERIMENTS
import scripted

exp, root = sys.argv[1], sys.argv[2].rstrip("/")
runs = [a.rsplit("=", 1) for a in sys.argv[3:]]
SPL = list(EXPERIMENTS[exp][2])


def rows_for(d):
    """({split: row}, description of the source)"""
    if os.path.exists(f"{d}/final_eval/DONE"):
        info = open(f"{d}/final_eval/DONE").read().strip()
        n = int(info.split(",")[1].split()[0]); meta = json.load(open(f"{d}/data/meta.json"))
        return {r["split"]: r for r in analyze_final(f"{d}/final_eval", exp, n, think=meta.get("think", False), math_params=meta.get("math_params"))}, f"final checkpoint ({info})"
    a = analyze(d); ev = [r for r in a["rows"] if r["kind"] == "val"]
    full = [s for s in sorted({r["step"] for r in ev}) if sum(r["n"] for r in ev if r["step"] == s) >= a["meta"]["n_val"]]
    if not full:
        return {}, "no eval"
    return {r["split"]: r for r in ev if r["step"] == full[-1]}, f"in-training eval at step {full[-1]} ({a['meta']['n_val'] // len(SPL)} mazes per split)"


T = []
p = f"{root}/pretrained/final_eval_{exp}"
if os.path.exists(f"{p}/DONE"):
    n = int(open(f"{p}/DONE").read().split(",")[1].split()[0])
    T.append(("pretrained Qwen3-1.7B", {r["split"]: r for r in analyze_final(p, exp, n)}, f"{n} mazes per split"))
for label, name in runs:
    if os.path.isdir(f"{root}/{name}"):
        r, src = rows_for(f"{root}/{name}")
        if r:
            T.append((label, r, src))
f3 = lambda x: "–" if x is None else f"{x:.2f}"
cell = lambda r, k: f3(r.get(k)) + (f" ±{r['team_success_se']:.2f}" if k == "team_success" and "team_success_se" in r else "")
print(f"### Team success by eval split (Experiment {exp})\n")
print("| policy | " + " | ".join(SPL) + " | source |\n|" + "---|" * (len(SPL) + 2))
for label, r, src in T:
    print(f"| {label} | " + " | ".join(cell(r[s], "team_success") if s in r else "–" for s in SPL) + f" | {src} |")
if exp == "A":
    ref = scripted.evaluate("A", 2000, 4, {}, "terminal")
    for pol, name in (("assign", "scripted: non-redundant assignment"), ("random", "scripted: independent random"), ("same", "scripted: all take the same path")):
        print(f"| {name} | " + " | ".join(f3(ref[s][f"{pol}/team_success"]) for s in SPL) + " | 2000 mazes per split |")
key = "d1" if exp == "A" else "id"
print(f"\n### Diversity and coordination on `{key}`\n")
print("| policy | agent success | unique dead ends | unique root branches | successful-strategy coverage | path overlap | choice entropy (bits) | agent MI (bits) | turns/agent | tokens/agent | invalid actions/agent |\n|" + "---|" * 11)
for label, r, src in T:
    if key in r:
        x = r[key]
        print(f"| {label} | {x['mean_success']:.2f} | {x['uniq_terminals']:.2f} | {x['uniq_branches']:.2f} | {x['coverage']:.2f} | {x['overlap']:.2f} | {x['choice_entropy']:.2f} | {x['agent_mi']:.2f} | {x['turns']:.1f} | {x['gen_tokens']:.0f} | {x['invalid']:.2f} |")
if exp == "B":
    print("\n### Which family teams end up in, and door accuracy (`id` split)\n")
    print("| policy | share of agents ending in add / mul / mod branch | door attempts correct: add / mul / mod | forced-branch completion: add / mul / mod |\n|---|---|---|---|")
    for label, r, src in T:
        if "id" in r:
            x = r["id"]; g = lambda d, f: f3(d.get(f))
            fc = " / ".join(f3(r[f"force_{f}"]["mean_success"]) if f"force_{f}" in r else "–" for f in ("add", "mul", "mod"))
            print(f"| {label} | {g(x['family_share'], 'add')} / {g(x['family_share'], 'mul')} / {g(x['family_share'], 'mod')} | {g(x['door_acc'], 'add')} / {g(x['door_acc'], 'mul')} / {g(x['door_acc'], 'mod')} | {fc} |")
