import os, json, asyncio, time, sys
os.environ["JUDGE_JSON_SCHEMA"]=os.environ.get("SCHEMA","1"); os.environ["JUDGE_MODEL"]="judge"; os.environ["JUDGE_DISABLE_THINKING"]="1"
os.environ["JUDGE_MAX_CONCURRENCY"]=os.environ.get("CONC","128")
from verl.trainer.ppo.diversity_judge import fetch_all_cluster_assignments_async
rows=json.load(open("polaris_256.json")); outs=json.load(open("rollouts_256.json"))  # 32 prompts x 8 samples
jobs=[{"context":rows[i%32]["messages"][0]["content"],"responses":outs[i%32],"prompt_id":i} for i in range(128)]
ntok=sum(len(t) for j in jobs for t in j["responses"])//4
t=time.time(); out=asyncio.run(fetch_all_cluster_assignments_async(jobs)); dt=time.time()-t
print(f"RESULT url={os.environ['JUDGE_BASE_URL']} conc={os.environ['JUDGE_MAX_CONCURRENCY']} schema={os.environ['JUDGE_JSON_SCHEMA']}: 128 jobs, ~{ntok//1000}k response tokens: {dt:.1f}s")
if os.environ.get("OUT"): json.dump(out, open(os.environ["OUT"], "w"))
