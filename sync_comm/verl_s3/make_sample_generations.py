"""Readable team transcripts, before vs after training, for one s3 run.
Usage: python make_sample_generations.py SAMPLES_DIR EARLY_AUDIT.jsonl LATE_AUDIT.jsonl OUT_DIR [--pre-max 15] [--post-min 150] [--seed 0]
Writes OUT_DIR/{pre_training,post_training}/{random,by_content}/*.md and OUT_DIR/README.md.
random: 10 teams drawn uniformly from the saved training teams of the phase (with or without messages).
by_content: up to 2 teams per message-content label of the DeepSeek audit (audit_messages.py), drawn from the audited teams."""
import argparse, collections, glob, json, os, random, re

ap = argparse.ArgumentParser()
ap.add_argument("samples"); ap.add_argument("early"); ap.add_argument("late"); ap.add_argument("out")
ap.add_argument("--pre-max", type=int, default=15); ap.add_argument("--post-min", type=int, default=150); ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
rng = random.Random(a.seed)
teams = {}
for f in glob.glob(os.path.join(a.samples, "train_step*.json")):
    d = json.load(open(f)); teams[d["uid"]] = d
phase = {"pre_training": [d for d in teams.values() if d["step"] <= a.pre_max], "post_training": [d for d in teams.values() if d["step"] >= a.post_min]}
audit = {"pre_training": {r["uid"]: r for r in map(json.loads, open(a.early))}, "post_training": {r["uid"]: r for r in map(json.loads, open(a.late))}}
ORDER = ["full_solution_or_answer", "verification_or_agreement", "partial_result", "approach_claim", "question_or_request", "correction_of_teammate", "division_proposal", "greeting_or_filler", "other"]


def timeline(d):
    ev = sorted(((e["t"], ag["agent_id"], e) for ag in d["agents"] for e in ag["events"] if e["type"] in ("send", "read")), key=lambda x: x[0])
    out, i = [], 0
    for t, who, e in ev:
        if e["type"] == "send":
            out.append(("send", i, t, who, e)); i += 1
        else:
            out.append(("read", None, t, who, e))
    return out


def quote(s):
    return "\n".join("> " + l for l in (s or "").strip().split("\n"))


def render(d, judged, title, why):
    L = [f"# {title}", "", why, "", f"- policy version {d['step']} (training step {d['step'] + 1}); problem `{d.get('problem_uid', d['uid'])[:8]}`, team {d.get('team_idx', 0)} of {d.get('teams_per_problem', 1)}",
         f"- team correctness {d['acc']:.2f}; distinct approach clusters {d['clusters']} of {len(d['agents'])}; set score {d['set_score']:.3f}; team advantage {d.get('team_adv', 0):+.3f}",
         f"- messages sent per agent {d['sends']:.2f}; read calls per agent {d['recv']:.2f}; mean generated tokens {d['gen_tokens']:.0f}", "", "## Problem", "", d["problem"].strip(), "", f"**Ground truth:** {d['gt']}", "",
         "## Outcome", "", "| agent | final answer | correct | approach cluster | sent | read calls | ended by |", "|---|---|---|---|---|---|---|"]
    for ag in d["agents"]:
        L.append(f"| {ag['agent_id']} | `{str(ag['answer'])[:60]}` | {'yes' if ag['correct'] else 'no'} | {ag['cluster']} | {ag['n_send']} | {ag['n_recv']} | {ag['finish']} |")
    tl = timeline(d); labels = {m.get("i"): m for m in (judged or {}).get("judge", {}).get("messages", [])}
    L += ["", f"## Message timeline ({sum(k == 'send' for k, *_ in tl)} messages)", "", "Token counts are each agent's own generated tokens, so the order across agents is approximate.", ""]
    if not any(k == "send" for k, *_ in tl):
        L.append("_No messages were sent in this team._")
    for kind, i, t, who, e in tl:
        if kind == "send":
            lab = labels.get(i)
            tag = f" — judge: **{lab.get('category')}**, {lab.get('timing')}" + (", contains a final answer" if lab.get("contains_final_answer") else "") if lab else ""
            L += [f"**[{i}] {who} → {e['to']}** (at {t} tokens){tag}", "", quote(e["text"]), ""]
        else:
            L += [f"_{who} read {e['n']} message(s) from {', '.join(e.get('from') or []) or 'nobody'} (at {t} tokens)_", ""]
    if judged:
        j = judged["judge"]
        L += ["## Judge's read of this team", "", j.get("summary", ""), "", f"- division of labor: {j.get('division_of_labor')}; receivers reacted: {j.get('receivers_reacted')}; answer adoption: {j.get('answer_adoption')}; effect: {j.get('effect')}",
              f"- {j.get('reaction_note', '')}" if j.get("reaction_note") else "", ""]
    L += ["## Full transcripts", ""]
    for ag in d["agents"]:
        L += [f"<details><summary><b>{ag['agent_id']}</b> — {'correct' if ag['correct'] else 'wrong'}, cluster {ag['cluster']}, answer <code>{str(ag['answer'])[:40]}</code></summary>", ""]
        for turn in ag["transcript"]:
            role = {"assistant": "agent", "tool_call": "tool call", "tool": "tool result", "notification": "notification", "user": "final-answer request"}.get(turn["role"], turn["role"])
            body = turn["content"].strip()
            L += [f"**{role}:**", "", ("```\n" + body + "\n```") if turn["role"] in ("tool_call", "tool", "notification") else body, ""]
        L += ["</details>", ""]
    return "\n".join(L)


index = ["# Team transcripts before vs after training: s³ set-score run", "",
         "Run: `/workspace/ckpt/s3team` on mi355x-4 (Qwen3.5-4B, 32 problems × 8 teams × 4 agents, team-level set-score reward). "
         f"**pre_training** = teams generated by policy versions 0–{a.pre_max} (the base model and its first few updates at lr 1e-6); "
         f"**post_training** = policy versions {a.post_min}+ (up to {max(d['step'] for d in teams.values())}).", "",
         "Source: the transcripts the run saves each step (`teams/samples/`). These are the first teams to finish in a step, so they skew to easier, faster problems.", "",
         "- `random/`: 10 teams drawn uniformly from the phase's saved teams, whether or not they exchanged messages.",
         "- `by_content/`: up to 2 teams per message-content label from the DeepSeek audit (see `S3_MESSAGING_FINDINGS.md`); each message in these files carries the judge's label.", "",
         "Each file has the problem, the outcome per agent, the message timeline, and every agent's full transcript (collapsed)."]
for ph in ("pre_training", "post_training"):
    pool = phase[ph]; index += ["", f"## {ph} ({len(pool)} saved teams)", "", "### random", "", "| file | version | correctness | clusters | messages |", "|---|---|---|---|---|"]
    os.makedirs(os.path.join(a.out, ph, "random"), exist_ok=True); os.makedirs(os.path.join(a.out, ph, "by_content"), exist_ok=True)
    for k, d in enumerate(sorted(rng.sample(pool, 10), key=lambda d: d["step"]), 1):
        n = sum(len([e for e in ag["events"] if e["type"] == "send"]) for ag in d["agents"]); fn = f"{k:02d}_v{d['step']}_{d['uid'][:8]}_t{d.get('team_idx', 0)}.md"
        open(os.path.join(a.out, ph, "random", fn), "w").write(render(d, audit[ph].get(d["uid"]), f"{ph.replace('_', ' ')} · random sample {k}", "Randomly drawn team."))
        index.append(f"| [{fn}]({ph}/random/{fn}) | {d['step']} | {d['acc']:.2f} | {d['clusters']} | {n} |")
    index += ["", "### by message content", "", "| label | file | version | correctness | clusters | messages with this label / all |", "|---|---|---|---|---|---|"]
    used = set()
    for cat in ORDER:
        cands = [r for r in audit[ph].values() if r["uid"] in teams and r["uid"] not in used and any(m.get("category") == cat for m in r["judge"].get("messages", []))]
        tot = sum(any(m.get("category") == cat for m in r["judge"].get("messages", [])) for r in audit[ph].values())
        if not cands:
            index.append(f"| {cat} | _none among the {len(audit[ph])} audited teams_ | | | | |"); continue
        cands.sort(key=lambda r: -sum(m.get("category") == cat for m in r["judge"]["messages"]) / max(len(r["judge"]["messages"]), 1)); top = cands[:max(2, len(cands) // 3)]
        for k, r in enumerate(rng.sample(top, min(2, len(top))), 1):
            d = teams[r["uid"]]; used.add(r["uid"]); nm = sum(m.get("category") == cat for m in r["judge"]["messages"]); fn = f"{cat}_{k}_v{d['step']}_{d['uid'][:8]}_t{d.get('team_idx', 0)}.md"
            open(os.path.join(a.out, ph, "by_content", fn), "w").write(render(d, r, f"{ph.replace('_', ' ')} · {cat.replace('_', ' ')} · example {k}",
                                                                              f"Chosen because the judge labelled {nm} of its {len(r['judge']['messages'])} messages **{cat}** ({tot} of the {len(audit[ph])} audited teams in this phase have such a message)."))
            index.append(f"| {cat} | [{fn}]({ph}/by_content/{fn}) | {d['step']} | {d['acc']:.2f} | {d['clusters']} | {nm} / {len(r['judge']['messages'])} |")
open(os.path.join(a.out, "README.md"), "w").write("\n".join(index) + "\n")
print("\n".join(index[-40:]))
