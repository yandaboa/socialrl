"""Run one judge configuration (model x protocol x thinking) over the benchmark items against an OpenAI-compatible endpoint.
Usage: python run_judge.py --base-url http://127.0.0.1:8200/v1 --model NAME --protocol rubric|strict|cc|pair --think off|on|na --items items.jsonl --out OUT.jsonl
Protocols (every one sees the same first 8000 characters of each solution that the training judge sees):
  rubric  the production training judge: Poly-EPO macro+micro clustering rubric, JSON with a chain_of_thought per response
  strict  rubric + the TEAM_RULES addendum ("judge only the mathematics actually carried out; when in doubt, same cluster")
  cc      "claimed vs executed": per solution, name what it claims and what it computes, then group by executed computation
  pair    one call per pair of solutions: "do these carry out essentially the same computation?"
Writes one line per item: {id, groups|null, pair_same|null, t, tin, tout, fails} and a final summary line to OUT.jsonl.summary."""
import argparse, asyncio, importlib.util, itertools, json, os, re, time
from openai import AsyncOpenAI

ap = argparse.ArgumentParser()
ap.add_argument("--base-url"); ap.add_argument("--model"); ap.add_argument("--protocol"); ap.add_argument("--think", default="na"); ap.add_argument("--items"); ap.add_argument("--out")
ap.add_argument("--concurrency", type=int, default=64); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--api-key", default="EMPTY"); ap.add_argument("--schema", type=int, default=1); ap.add_argument("--maxc", type=int, default=8000)   # 0 = full generation
a = ap.parse_args()
for p in (os.environ.get("CLUSTER_PROMPTS", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "cluster_prompts.py"), "/root/work/polyepo_fast/verl/trainer/ppo/cluster_prompts.py",
          os.path.expanduser("~/socialrl/polyepo/verl/trainer/ppo/cluster_prompts.py")):
    if p and os.path.exists(p):
        _s = importlib.util.spec_from_file_location("cluster_prompts", p); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m); math_cluster_fn = _m.math_cluster_fn; break
TEAM_RULES = """

    **ADDITIONAL RULES FOR THIS BATCH (they override the rules above where they conflict):**
    - These responses were written by agents working in a team. Ignore everything a response says about teammates, messages, plans, or about choosing a "different" approach. Judge ONLY the mathematics actually carried out.
    - Cluster on the macro-strategy that the response actually carries through to its answer. Differences in wording, ordering, exploration, restarts, abandoned attempts, or minor intermediate steps do NOT create a new cluster.
    - When in doubt, put two responses in the SAME cluster.
    - A response that only plans or discusses and never carries a method through to an answer gets cluster_id 100.
    """
CC = ('Four agents on one team each solved this problem. They were told the team scores higher when its members use different approaches, so agents often announce a distinct approach. '
      'Compare what each agent CLAIMS with the mathematics it actually EXECUTES.\n\n{sols}\n\nReply with JSON only, exactly this shape:\n'
      '{{"agents": [{{"i": <1-{n}>, "claimed": "<=6 words: approach it announces, or none>", "executed": "<=10 words: mathematics actually carried out>", "work": "<real | thin | none>", "exec_group": <int>}}]}}\n'
      'work: real = a derivation that reaches the answer; thin = a few lines; none = planning, chatter or loops only.\n'
      'exec_group: same number for agents whose EXECUTED computation is essentially the same (same key steps and intermediate quantities; different wording, notation, step order or method name '
      'do not make it different). Agents with work "none" each get their own number.')
PAIR = ('PROBLEM:\n{problem}\n\nTwo students each wrote a solution. They may announce approach names, talk about teammates, or say their approach is different; ignore all of that. '
        'Decide whether the two solutions carry out essentially the SAME computation: the same key steps and the same intermediate quantities. Different wording, notation, step order, '
        'or method name do not make them different.\n\n### Solution 1\n{a}\n\n### Solution 2\n{b}\n\n'
        'Reply with JSON only: {{"solution_1_computes": "<=12 words", "solution_2_computes": "<=12 words", "same": true|false}}')
THINK = {"off": {"chat_template_kwargs": {"enable_thinking": False}}, "on": {"chat_template_kwargs": {"enable_thinking": True}}, "na": {}, "r": {}}[a.think]      # r = model that always reasons (no switch): same token budget and lenient parsing as "on"
RULES2 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "team_rules_v2.txt")).read()
MAXTOK = {"rubric": 3072, "strict": 3072, "strict2": 3072, "cc": 1024, "pair": 300}[a.protocol] + (12000 if a.think in ("on", "r") else 0)
cl = AsyncOpenAI(base_url=a.base_url, api_key=a.api_key, timeout=900, max_retries=0)


def schema_for(n):
    if a.protocol in ("rubric", "strict", "strict2"):
        item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
        return {"type": "object", "properties": {str(i): item for i in range(1, n + 1)}, "required": [str(i) for i in range(1, n + 1)]}
    if a.protocol == "cc":
        ag = {"type": "object", "properties": {"i": {"type": "integer"}, "claimed": {"type": "string"}, "executed": {"type": "string"}, "work": {"type": "string", "enum": ["real", "thin", "none"]}, "exec_group": {"type": "integer"}},
              "required": ["i", "claimed", "executed", "work", "exec_group"]}
        return {"type": "object", "properties": {"agents": {"type": "array", "items": ag, "minItems": n, "maxItems": n}}, "required": ["agents"]}
    return {"type": "object", "properties": {"solution_1_computes": {"type": "string"}, "solution_2_computes": {"type": "string"}, "same": {"type": "boolean"}}, "required": ["solution_1_computes", "solution_2_computes", "same"]}


async def call(q, n, sem, st):
    kw = {}
    if a.schema and a.think not in ("on", "r"):      # with thinking on, a forced JSON grammar would suppress the reasoning, so parse leniently instead
        kw["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": schema_for(n)}}
    async with sem:
        for attempt in range(2):
            t0 = time.time()
            try:
                r = await cl.chat.completions.create(model=a.model, messages=[{"role": "user", "content": q}], temperature=0.0, max_tokens=MAXTOK, extra_body=THINK or None, **kw)
                st["t"] += time.time() - t0; st["tin"] += r.usage.prompt_tokens; st["tout"] += r.usage.completion_tokens; st["calls"] += 1
                txt = (r.choices[0].message.content or "").split("</think>")[-1].split("<|message|>")[-1]
                return json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
            except Exception as e:
                st["fails"] += 1; st["err"] = repr(e)[:200]
    return None


async def one(it, sem):
    rs = [(r or "") if not a.maxc else (r or "")[:a.maxc] + ("\n...[truncated]" if len(r or "") > a.maxc else "") for r in it["responses"]]; n = len(rs); st = dict(t=0.0, tin=0, tout=0, calls=0, fails=0)
    out = dict(id=it["id"], groups=None, pair_same=None)
    try:
        if a.protocol in ("rubric", "strict", "strict2"):
            sp, up = math_cluster_fn(it["problem"], rs)
            j = await call(f"{sp}{ {'strict': TEAM_RULES, 'strict2': RULES2}.get(a.protocol, '') }\n\n{up}", n, sem, st)
            if j: out["groups"] = [int(j[str(i)]["cluster_id"]) for i in range(1, n + 1)]
        elif a.protocol == "cc":
            sols = "\n\n".join(f"### Agent {i + 1}\n{r}" for i, r in enumerate(rs))
            j = await call(f"PROBLEM:\n{it['problem'][:1500]}\n\n" + CC.format(sols=sols, n=n), n, sem, st)
            if j:
                ag = sorted(j["agents"], key=lambda x: int(x["i"])); assert len(ag) == n
                out["groups"] = [int(x["exec_group"]) for x in ag]; out["work"] = [x.get("work") for x in ag]
        else:
            prs = list(itertools.combinations(range(n), 2))
            J = await asyncio.gather(*(call(PAIR.format(problem=it["problem"][:1500], a=rs[x], b=rs[y]), n, sem, st) for x, y in prs))
            if all(j is not None and isinstance(j.get("same"), bool) for j in J): out["pair_same"] = {f"{x}{y}": j["same"] for (x, y), j in zip(prs, J)}
    except Exception as e:
        st["err"] = repr(e)[:200]
    return {**out, **st}


async def main():
    items = [json.loads(l) for l in open(a.items)]
    if a.limit: items = items[:a.limit]
    sem = asyncio.Semaphore(a.concurrency); t0 = time.time(); R = await asyncio.gather(*(one(it, sem) for it in items)); wall = time.time() - t0
    with open(a.out, "w") as o:
        for r in R: o.write(json.dumps(r) + "\n")
    ok = sum(r["groups"] is not None or r["pair_same"] is not None for r in R)
    summ = dict(model=a.model, protocol=a.protocol, think=a.think, items=len(R), ok=ok, wall=round(wall, 1), calls=sum(r["calls"] for r in R), tin=sum(r["tin"] for r in R), tout=sum(r["tout"] for r in R),
                fails=sum(r["fails"] for r in R), concurrency=a.concurrency, err=next((r["err"] for r in R if r.get("err")), None))
    json.dump(summ, open(a.out + ".summary", "w")); print(json.dumps(summ))
asyncio.run(main())
