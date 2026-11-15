"""Write N random saved eval teams of a run as readable Markdown.  Usage: python export_eval_samples.py SAMPLES_DIR OUT_DIR LO HI [N=20] [CLAIM_CHECK.jsonl]
LO-HI = range of 'eval after K updates'.  If a claim_check.py output is given, each file also shows DeepSeek's claimed-vs-executed read."""
import glob, json, os, random, re, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_sample_generations.py")).read()
exec(src[src.index("def timeline"):src.index("\nindex = ")])
S, OUT, LO, HI = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); N = int(sys.argv[5]) if len(sys.argv) > 5 else 20
cc = {r["file"]: r for r in map(json.loads, open(sys.argv[6]))} if len(sys.argv) > 6 else {}
fs = [f for f in sorted(glob.glob(os.path.join(S, "val_step*.json"))) if LO <= int(re.search(r"step(\d+)_", f)[1]) <= HI]
pick = sorted(random.Random(0).sample(fs, min(N, len(fs)))); os.makedirs(OUT, exist_ok=True)
idx = [f"# {len(pick)} random eval teams, evals after {LO}-{HI} updates", "", f"Drawn uniformly (seed 0) from the {len(fs)} eval teams the run saved in that range.", "",
       "| file | eval after | correctness | judge clusters | DeepSeek executed-computation groups | messages |", "|---|---|---|---|---|---|"]
for k, f in enumerate(pick, 1):
    d = json.load(open(f)); c = cc.get(os.path.basename(f)); fn = f"{k:02d}_eval{d['step']}_{d['uid'][:8]}.md"
    md = render(d, None, f"Eval team {k} (after {d['step']} updates)", "Randomly drawn eval team.")
    if c:
        tab = ["## Claimed vs executed (DeepSeek, first 8,000 characters of each solution)", "", "| agent | claims | actually computes | work | computation group | judge cluster |", "|---|---|---|---|---|---|"]
        tab += [f"| {ag['agent_id']} | {a['claimed']} | {a['executed']} | {a['work']} | {a['exec_group']} | {ag['cluster']} |" for ag, a in zip(d["agents"], c["agents"])]
        md = md.replace("## Full transcripts", "\n".join(tab) + "\n\n## Full transcripts")
    open(os.path.join(OUT, fn), "w").write(md)
    idx.append(f"| [{fn}]({fn}) | {d['step']} | {d['acc']:.2f} | {d['clusters']} | {len({a['exec_group'] for a in c['agents']}) if c else '-'} | {sum(a['n_send'] for a in d['agents'])} |")
open(os.path.join(OUT, "README.md"), "w").write("\n".join(idx) + "\n")
