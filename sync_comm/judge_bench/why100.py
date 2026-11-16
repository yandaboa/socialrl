"""Ask the judge (strict prompt, full length) again for teams where a CORRECT solution got cluster 100, and keep its chain_of_thought."""
import asyncio, json, os, sys, importlib.util
from openai import AsyncOpenAI
H = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("cp", os.path.join(H, "cluster_prompts.py")); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
RULES = open(os.path.join(H, "team_rules.txt")).read()
G = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(H, "data/gold.jsonl"))}
I = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(H, "data/items_nat_full.jsonl"))}
R = [json.loads(l) for l in open(os.path.join(H, "out_full/q38fp8-endpoint_c0__strict__off.jsonl"))]
pick = [r for r in R if r["id"] in I and r.get("groups") and any(g == 100 and c for g, c in zip(r["groups"], G[r["id"]]["correct"])) and "final" in G[r["id"]]["slice"]][:24]
cl = AsyncOpenAI(base_url=sys.argv[1], api_key=os.environ["JUDGE_API_KEY"], timeout=900)
async def one(r):
    it = I[r["id"]]; sp, up = _m.math_cluster_fn(it["problem"], it["responses"])
    x = await cl.chat.completions.create(model="judge", messages=[{"role": "user", "content": f"{sp}{RULES}\n\n{up}"}], temperature=0, max_tokens=3072, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    try: d = json.loads(x.choices[0].message.content)
    except Exception: return None
    return [dict(id=r["id"], i=k, correct=G[r["id"]]["correct"][k - 1], cot=d[str(k)]["chain_of_thought"], tail=it["responses"][k - 1][-300:]) for k in range(1, 5) if int(d[str(k)]["cluster_id"]) == 100]
async def main():
    out = [y for x in await asyncio.gather(*(one(r) for r in pick)) if x for y in x]
    json.dump(out, open(os.path.join(H, "data/why100.json"), "w"), indent=1); print(len(out))
asyncio.run(main())
