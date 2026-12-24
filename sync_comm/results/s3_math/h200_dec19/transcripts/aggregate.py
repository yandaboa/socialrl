"""Tables from reads.jsonl (summarise.py), next to the training judge's approach count on the same teams, and one synthesis per
checkpoint written by the same reader from its own per-team summaries (checkpoints shown to it as A-E). Writes reads_tables.md,
synthesis.json. Usage: python aggregate.py [--synth 1]"""
import argparse, asyncio, collections, json, os, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk")
TAGS = [("h_sft", "SFT start"), ("h_poly100", "Diversity 100"), ("h_poly200", "Diversity 200"), ("h_any100", "MARL 100"), ("h_any200", "MARL 200")]
ap = argparse.ArgumentParser(); ap.add_argument("--synth", type=int, default=0); a = ap.parse_args()
R = collections.defaultdict(list)
for l in open(f"{HERE}/reads.jsonl"):
    r = json.loads(l); R[r["tag"]].append(r)
ids = set.intersection(*(set(x["id"] for x in R[t]) for t, _ in TAGS)); R = {t: [x for x in R[t] if x["id"] in ids] for t, _ in TAGS}
judge = {}
for t, _ in TAGS:
    for l in open(f"{D}/{t}/polaris_test.clusters.jsonl"):
        c = json.loads(l); judge[(t, c["id"], c["team"])] = c
def judge_count(t, i):
    c = judge.get((t, i, 0))          # 100 is the judge's "no real work" cluster, left out as in passk.py
    return None if not c or c.get("judge_fail") or not c.get("clusters") else len({x for x in c["clusters"] if x != 100})
L = []; P = L.append
P(f"Teams read per checkpoint: {len(ids)} (the same problems, team 0 of each; {collections.Counter(x['group'] for x in R['h_sft'])})\n")
def table(title, rows):
    P(f"**{title}**\n"); P("| | " + " | ".join(n for _, n in TAGS) + " |"); P("|---|" + "---|" * len(TAGS))
    for name, f in rows: P(f"| {name} | " + " | ".join(f(R[t], t) for t, _ in TAGS) + " |")
    P("")
def share(field, value): return lambda rs, t: f"{np.mean([ag.get(field) == value for r in rs for ag in r['agents']]):.2f}"
def tmean(f, fmt="{:.2f}"): return lambda rs, t: fmt.format(np.mean([f(r) for r in rs]))
table("Per agent (share of the agents read)", [
    ("carried out the method it claimed", share("executed", "claimed")), ("carried out a different method", share("executed", "different")), ("no real method", share("executed", "none")),
    ("work is sound", share("quality", "sound")), ("real mathematics with an error", share("quality", "flawed")), ("nonsense (invented facts, method does not apply)", share("quality", "nonsense")),
    ("ignored teammates", share("used_teammates", "ignored")), ("only acknowledged them", share("used_teammates", "acknowledged_only")), ("changed method because of them", share("used_teammates", "changed_method")),
    ("checked its answer against theirs", share("used_teammates", "checked_against")), ("adopted a teammate's answer", share("used_teammates", "adopted_answer")),
    ("answer derived", share("ending", "derived")), ("answer guessed", share("ending", "guessed")), ("cut off", share("ending", "cut_off")), ("degenerate ending", share("ending", "degenerate"))])
table("Per team", [
    ("some agent correct", tmean(lambda r: max(r["correct"]))),
    ("distinct methods carried out (reader)", tmean(lambda r: r["distinct_methods_executed"])),
    ("approaches counted by the training judge, same teams", lambda rs, t: (lambda v: f"{np.mean(v):.2f}" if v else "n/a")([c for c in (judge_count(t, r["id"]) for r in rs) if c is not None])),
    ("distinct methods among correct agents, teams with 1+ correct (reader)", lambda rs, t: f"{np.mean([r['distinct_correct_methods'] for r in rs if max(r['correct'])]):.2f}"),
    ("two agents, different names, same computation", tmean(lambda r: bool(r["relabelled_same_method"]))),
    ("agents with a decorative method name", tmean(lambda r: r["decorative_method_names"])),
    ("board: claims only", tmean(lambda r: r["board_use"] == "claims_only")), ("board: claims and reports", tmean(lambda r: r["board_use"] == "claims_and_reports")), ("board: a message changed what someone did", tmean(lambda r: r["board_use"] == "real_exchange"))])
fails = sorted({r["why_failed"] for t, _ in TAGS for r in R[t] if not max(r["correct"]) and r["why_failed"]})
table("Why a team failed (share of the failed teams read)", [(f, (lambda f: lambda rs, t: (lambda b: f"{np.mean([r['why_failed'] == f for r in b]):.2f}" if b else "n/a")([r for r in rs if not max(r["correct"])]))(f)) for f in fails] +
      [("failed teams read", lambda rs, t: str(sum(1 for r in rs if not max(r["correct"]))))])
for g in ("hard", "medium", "easy"):
    P(f"Distinct methods carried out, {g} problems: " + "; ".join(f"{n} {np.mean([r['distinct_methods_executed'] for r in R[t] if r['group'] == g]):.2f}" for t, n in TAGS) + "\n")
open(f"{HERE}/reads_tables.md", "w").write("\n".join(L)); print("\n".join(L))

if a.synth:
    from openai import AsyncOpenAI
    KEY = os.environ.get("OPENRELAY_API_KEY") or [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
    cl = AsyncOpenAI(base_url="https://inference.openrelay.inc/v1", api_key=KEY, timeout=900); MODEL = "openrelay/deepseek-v4.1-flash-abliterated"
    async def synth(letter, t):
        body = "\n".join(f"- [{r['group']}, {sum(r['correct'])}/4 correct, methods claimed: {'; '.join(str(ag.get('claimed_method')) for ag in r['agents'])}] {r['summary']}" for r in R[t])
        q = (f"Below are notes on {len(R[t])} teams of four agents from ONE version of a model (version {letter}), each solving a different maths problem with a shared message board. "
             f"Write what a reader should know about how this version's agents behave: what they say on the board, whether the claimed methods are real, how they use each other, how they end, and the typical way a team fails. "
             f"Be concrete and plain, 120-160 words, no bullet points, no praise. Then one line starting 'Odd:' naming anything strange that recurs (or 'Odd: nothing').\n\n{body}")
        for _ in range(3):
            try:
                x = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": q}], temperature=0, max_tokens=6000); return t, (x.choices[0].message.content or "").strip()
            except Exception as e: err = e; await asyncio.sleep(5)
        return t, f"FAILED {err!r}"[:200]
    async def main(): return dict(await asyncio.gather(*(synth("ABCDE"[i], t) for i, (t, _) in enumerate(TAGS))))
    S = asyncio.run(main()); json.dump(S, open(f"{HERE}/synthesis.json", "w"), indent=1, ensure_ascii=False)
    for t, n in TAGS: print(f"\n## {n}\n{S[t]}")
