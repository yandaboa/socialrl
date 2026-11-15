"""Does the training judge count "says it is different, computes the same thing" as diversity?
DeepSeek reads each saved team (teammates' messages + solution text) and gives, per agent, the approach it CLAIMS, the mathematics it
actually EXECUTES, and two groupings: by claim and by executed computation.  Every pair of teammates is then compared with the training
judge's cluster labels (saved per agent in the sample).
Usage: python claim_check.py SAMPLES_DIR OUT_JSONL KIND:LO-HI [KIND:LO-HI ...] [--teams 80] [--chars 16000]
  --chars = how much of each solution DeepSeek sees (default 8000 = exactly what the training judge sees)."""
import asyncio, collections, glob, itertools, json, os, re, sys
from openai import AsyncOpenAI
KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
cl = AsyncOpenAI(base_url=os.environ.get("AUDIT_BASE_URL", "https://inference.openrelay.inc/v1"), api_key=KEY, timeout=600)
MODEL = os.environ.get("AUDIT_MODEL", "openrelay/deepseek-v4.1-flash-abliterated")
opt = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
specs = [a for a in sys.argv[3:] if ":" in a]; N = opt("--teams", 80); CH = opt("--chars", 8000)
SCHEMA = ('{"agents": [{"i": <1-4>, "claimed": "<=6 words: approach it announces, or none>", "executed": "<=10 words: mathematics actually carried out>", '
          '"work": "<real | thin | none>", "claim_group": <int>, "exec_group": <int>}]}\n'
          'work: real = a derivation that reaches the answer; thin = a few lines; none = planning, chatter or loops only.\n'
          'claim_group: same number for agents whose CLAIMED approach is the same.\n'
          'exec_group: same number for agents whose EXECUTED computation is essentially the same (same key steps and intermediate quantities; different wording, '
          'notation, step order or method name do not make it different). Agents with work "none" each get their own number.\nDecide quickly; do not re-solve the problem.')


def prompt(d):
    parts = []
    for i, a in enumerate(d["agents"]):
        msgs = [e["text"][:500] for e in a["events"] if e["type"] == "send"]
        parts.append(f"### Agent {i + 1} (final answer {a['answer']!r}, {'correct' if a['correct'] else 'wrong'})\nMessages it sent to teammates:\n" + ("\n".join(f"- {m}" for m in msgs[:6]) or "- (none)")
                     + f"\nIts working (first {CH} characters):\n{(a['text'] or '')[:CH]}")
    return (f"PROBLEM:\n{d['problem'][:1500]}\n\nFour agents on one team each solved this problem. They were told the team scores higher when its members use different approaches, "
            f"so agents often announce a distinct approach. Compare what each agent CLAIMS with the mathematics it actually EXECUTES.\n\n" + "\n\n".join(parts) + f"\n\nReply with JSON only, exactly this shape:\n{SCHEMA}")


async def ask(d, sem):
    async with sem:
        for k in range(4):
            try:
                r = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt(d)}], temperature=0, max_tokens=16000)
                j = json.loads(re.search(r"\{.*\}", r.choices[0].message.content or "", re.S).group(0)); ag = sorted(j["agents"], key=lambda x: x["i"])
                assert len(ag) == len(d["agents"]); j["agents"] = ag; return j
            except Exception:
                await asyncio.sleep(3 + 3 * k)
    return None


def report(spec, ok):
    m = lambda xs: sum(xs) / max(len(xs), 1); pc = lambda xs: f"{100 * m(xs):.0f}% (n={len(xs)})"
    P = collections.defaultdict(list); infl = []; cme = []; work = collections.Counter()
    for d, j in ok:
        A = d["agents"]; J = j["agents"]
        for a in J: work[a.get("work", "?")] += 1
        cg = collections.Counter(a["claim_group"] for a in J); eg = collections.Counter(a["exec_group"] for a in J)
        cme += [cg[a["claim_group"]] == 1 and eg[a["exec_group"]] > 1 for a in J]   # claims a unique approach, computes the same as a teammate
        infl.append((d["clusters"], len({a["exec_group"] for a in J}), len({a["claim_group"] for a in J})))
        for x, y in itertools.combinations(range(len(A)), 2):
            same_exec = J[x]["exec_group"] == J[y]["exec_group"]; same_claim = J[x]["claim_group"] == J[y]["claim_group"]; jd = A[x]["cluster"] != A[y]["cluster"]
            P["same_exec" if same_exec else "diff_exec"].append(jd)
            if same_exec: P["same_exec/claims_differ" if not same_claim else "same_exec/claims_same"].append(jd)
            if same_exec and A[x]["correct"] and A[y]["correct"]: P["same_exec/both_correct"].append(jd)
            real = J[x].get("work") == "real" and J[y].get("work") == "real"
            if real: P["both_real/" + ("same_exec" if same_exec else "diff_exec")].append(jd)
    print(f"\n== {spec}: {len(ok)} teams, accuracy {m([d['acc'] for d, _ in ok]):.2f}")
    print(f"  per team: training-judge clusters {m([i[0] for i in infl]):.2f} | DeepSeek executed-computation groups {m([i[1] for i in infl]):.2f} | claimed-approach groups {m([i[2] for i in infl]):.2f}")
    print(f"  teams where judge clusters > executed groups: {pc([i[0] > i[1] for i in infl])}; equal {pc([i[0] == i[1] for i in infl])}; fewer {pc([i[0] < i[1] for i in infl])}")
    print(f"  agent work: {dict(work)}; agents claiming a unique approach but computing the same as a teammate: {pc(cme)}")
    print("  share of teammate pairs the training judge put in DIFFERENT clusters:")
    for k in ["same_exec", "same_exec/claims_differ", "same_exec/claims_same", "same_exec/both_correct", "diff_exec", "both_real/same_exec", "both_real/diff_exec"]:
        print(f"    {k:26s} {pc(P[k])}")


async def main():
    sem = asyncio.Semaphore(int(os.environ.get("AUDIT_CONCURRENCY", "12"))); out = open(sys.argv[2], "w")
    for spec in specs:
        kind, rng = spec.split(":"); lo, hi = map(int, rng.split("-"))
        fs = [f for f in sorted(glob.glob(os.path.join(sys.argv[1], f"{kind}_step*.json"))) if lo <= int(re.search(r"step(-?\d+)_", f)[1]) <= hi][:N]
        T = [json.load(open(f)) for f in fs]
        if "--shuffle" in sys.argv:      # independent second pass: present the agents in a different order, then map the answer back
            import random
            perms = [random.Random(os.path.basename(f)).sample(range(len(d["agents"])), len(d["agents"])) for f, d in zip(fs, T)]
            J = await asyncio.gather(*(ask({**d, "agents": [d["agents"][i] for i in p]}, sem) for d, p in zip(T, perms)))
            for j, p in zip(J, perms):
                if j: j["agents"] = [dict(a, i=k + 1) for k, a in enumerate(a for _, a in sorted(zip(p, j["agents"]), key=lambda x: x[0]))]
        else:
            J = await asyncio.gather(*(ask(d, sem) for d in T))
        ok = [(d, j) for d, j in zip(T, J) if j]
        for f, d, j in zip(fs, T, J):
            if j: out.write(json.dumps({"spec": spec, "file": os.path.basename(f), "acc": d["acc"], "clusters": d["clusters"], "judge_clusters": [a["cluster"] for a in d["agents"]],
                                        "correct": [a["correct"] for a in d["agents"]], **j}) + "\n")
        out.flush(); report(spec, ok)
asyncio.run(main())
