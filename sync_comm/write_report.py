"""Assemble the morning report: narrative + merged metric tables + DeepSeek audit aggregates.
Usage: python write_report.py OUT_MD results/node results/vm"""
import collections, glob, json, os, sys

out_md, dirs = sys.argv[1], sys.argv[2:]
t = {}
for d in dirs:
    for f in glob.glob(f"{d}/report_*.json"):
        t.update(json.load(open(f)))
ROWS = [("qwen3_4b_base", "Qwen3-4B-Base"), ("polyepo_500", "Poly-EPO step 500 (RL from Qwen3-4B-Base)"), ("qwen3_4b", "Qwen3-4B post-trained (no think)"),
        ("qwen3p5_4b_base_nt", "Qwen3.5-4B-Base (no think)"), ("qwen3p5_4b_base", "Qwen3.5-4B-Base (think default)"), ("qwen3p5_4b", "Qwen3.5-4B (no think, 4k)"),
        ("qwen3p5_4b_8k", "Qwen3.5-4B (no think, 8k)"), ("qwen3p5_9b", "Qwen3.5-9B (no think)"), ("qwen3p5_4b_think", "Qwen3.5-4B (think, 12k)"), ("qwen3p5_4b_v019", "Qwen3.5-4B (no think; MI355X, vLLM 0.19, 2-14% degenerate outputs; AIME25 at 8k)"), ("qwen3p5_4b_v029", "Qwen3.5-4B (no think; MI355X, vLLM 0.29, clean)")]
CONDS = [("indep", "independent"), ("private", "own msg only"), ("sync", "1 sync round"), ("sync2", "2 sync rounds"), ("leader", "coordinator"), ("insight", "mid-solve insight"), ("critique", "see answers, revise"), ("async", "async messaging"), ("async_claim", "async + opening claim"), ("s3", "s3 swarm harness (teams of 8)"), ("s3_nocomm", "s3 prompt, messaging removed"), ("s3_n4", "s3 harness, teams of 4"), ("s3_n16", "s3 harness, teams of 16")]


def cell(v, k, d=3):
    x = v.get(k)
    return "–" if x is None or x[0] != x[0] else f"{x[0]:.{d}f}"


def table(es):
    lines = ["| model | protocol | tool-call | mean@1 | pass@8 (±SE) | maj@8 | judge clusters /8 | set score | len | clip |", "|---|---|---|---|---|---|---|---|---|---|"]
    for m, ml in ROWS:
        for c, cl in CONDS:
            v = t.get(f"{m}__{es}__{c}")
            if v:
                lines.append(f"| {ml} | {cl} | {cell(v, 'tool', 2)} | {cell(v, 'acc')} | {cell(v, 'pass8')}±{v['pass8'][1]:.3f} | {cell(v, 'maj')} | {cell(v, 'uniq', 2)} | {cell(v, 'setscore')} | {cell(v, 'len', 0)} | {cell(v, 'clip', 2)} |")
    return "\n".join(lines)


# audit aggregates
recs = []
for d in dirs:
    for f in glob.glob(f"{d}/*audit*.jsonl"):
        recs += [json.loads(l) for l in open(f)]
by = collections.OrderedDict()
for r in recs:
    by.setdefault(r["tag"], []).append(r)


def audit_table():
    lines = ["| run | teams | coordination clear/weak/none | agents switched method because of teammates (/8) | distinct methods in solutions | copying or degenerate text (teams) | judge: communication helped yes/no/unclear |", "|---|---|---|---|---|---|---|"]
    order = {m: i for i, (m, _) in enumerate(ROWS)}
    for tag in sorted(by, key=lambda x: (order.get(x.split("__")[0], 99), x)):
        xs = [x for x in by[tag] if x["judgement"]]
        if not xs or tag.split("__")[2] == "indep":
            continue
        cat = lambda k, vals: "/".join(str(sum(1 for x in xs if str(x["judgement"].get(k, "")).lower().startswith(v))) for v in vals)
        num = lambda k: sum(float(x["judgement"].get(k) or 0) for x in xs) / len(xs)
        lines.append(f"| {tag} | {len(xs)} | {cat('coordination_evidence', ['clear', 'weak', 'none'])} | {num('solutions_switched_due_to_team'):.1f} | {num('distinct_methods_in_solutions'):.1f} | "
                     f"{sum(1 for x in xs if x['judgement'].get('copying_or_degenerate'))}/{len(xs)} | {cat('communication_helped', ['yes', 'no', 'unclear'])} |")
    return "\n".join(lines)


NARRATIVE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "REPORT_NARRATIVE.md")).read()
def table_rows(prefix_conds, models):
    lines = ["| model | set | protocol | agents sending ≥1 msg | mean@1 | pass@N (±SE) | maj@N | judge clusters /N | set score | tokens | allowance spent |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, ml in ROWS:
        if m not in models:
            continue
        for es in ("math_500", "aime25"):
            for c, cl in CONDS:
                if c not in prefix_conds:
                    continue
                v = t.get(f"{m}__{es}__{c}")
                if v:
                    lines.append(f"| {ml} | {es} | {cl} | {cell(v, 'tool', 2)} | {cell(v, 'acc')} | {cell(v, 'pass8')}±{v['pass8'][1]:.3f} | {cell(v, 'maj')} | {cell(v, 'uniq', 2)} | {cell(v, 'setscore')} | {cell(v, 'len', 0)} | {cell(v, 'clip', 2)} |")
    return "\n".join(lines)


doc = NARRATIVE.replace("{{TABLE_MATH}}", table("math_500")).replace("{{TABLE_AIME}}", table("aime25")).replace("{{TABLE_AUDIT}}", audit_table())
doc = doc.replace("{{TABLE_S3}}", table_rows(["indep", "async", "async_claim", "s3_nocomm", "s3", "s3_n4", "s3_n16"], ["qwen3p5_4b_v029"]))
open(out_md, "w").write(doc)
print("wrote", out_md, len(t), "cells,", len(recs), "audited teams")
