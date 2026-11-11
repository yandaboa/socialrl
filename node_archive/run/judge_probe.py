import os, json, asyncio, time
from openai import AsyncOpenAI
from verl.trainer.ppo.cluster_prompts import math_cluster_fn
os.environ["JUDGE_JSON_SCHEMA"]="1"; os.environ["JUDGE_BASE_URL"]="http://127.0.0.1:8100/v1"; os.environ["JUDGE_MODEL"]="judge"; os.environ["JUDGE_DISABLE_THINKING"]="1"
from verl.trainer.ppo.diversity_judge import fetch_all_cluster_assignments_async
rows = json.load(open("math500_40.json")); outs = json.load(open("out_greedy40.json"))
texts = [o[0] for o in outs]
jobs = [(rows[i]["messages"][0]["content"], texts[i:i+8]) for i in range(0, 40, 8)]
client = AsyncOpenAI(base_url="http://127.0.0.1:8100/v1", api_key="EMPTY")
async def one(ctx, resps):
    sp, up = math_cluster_fn(ctx, resps)
    c = await client.chat.completions.create(model="judge", messages=[{"role":"user","content":sp+"\n\n"+up}], response_format={"type":"json_object"}, temperature=0.0, max_tokens=4096, extra_body={"chat_template_kwargs":{"enable_thinking":False}})
    return c.choices[0].message.content, c.usage.prompt_tokens, c.usage.completion_tokens, c.choices[0].finish_reason
async def main():
    res = await asyncio.gather(*[one(c, r) for c, r in jobs])
    for txt, pt, ct, fr in res:
        try:
            d = json.loads(txt); ids = [d[str(i)]["cluster_id"] for i in range(1, 9)]; print("OK", pt, ct, fr, ids)
        except Exception as e:
            print("FAIL", pt, ct, fr, repr(e)); print(txt[:1500]); print("...", txt[-300:])
asyncio.run(main())
