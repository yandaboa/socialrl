import os, json, asyncio, time
os.environ["JUDGE_JSON_SCHEMA"]="1"; os.environ["JUDGE_BASE_URL"]="http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1"; os.environ["JUDGE_MODEL"]="judge"; os.environ["JUDGE_DISABLE_THINKING"]="1"
os.environ["JUDGE_MAX_CONCURRENCY"]=os.environ.get("CONC","128")
from verl.trainer.ppo.diversity_judge import fetch_all_cluster_assignments_async
rows=json.load(open("math500_40.json")); outs=json.load(open("out_greedy40.json")); texts=[o[0] for o in outs]
jobs=[{"context":rows[i%40]["messages"][0]["content"],"responses":[texts[(i*8+j)%40] for j in range(8)],"prompt_id":i} for i in range(128)]
ntok=sum(len(t) for j in jobs for t in j["responses"])//4
t=time.time(); out=asyncio.run(fetch_all_cluster_assignments_async(jobs)); dt=time.time()-t
fails=sum(1 for o in out if o==list(range(1,9)))
print(f"RESULT 128 jobs, ~{ntok//1000}k response tokens: {dt:.1f}s; all-distinct outputs: {fails}")
