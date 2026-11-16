"""How long does judging add to a training step with a remote judge?  Replays the real team-finish times of training steps
(data/arrivals.json, from the base-model run) and sends each team's judge call (strict prompt, final-policy transcripts) when it would
have been issued.  Reports per-call latency and the tail: time from the LAST team finishing rollout to the last judge result,
which is what the step waits for.  Also a pure burst (all 256 at once).
Usage: python replay_step.py BASE_URL MODEL [steps...]   env: JUDGE_KEY"""
import asyncio, json, os, sys, time, random, importlib.util
from openai import AsyncOpenAI
H = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("cp", os.path.join(H, "cluster_prompts.py")); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
TEAM_RULES = open(os.path.join(H, "team_rules.txt")).read()
URL, MODEL = sys.argv[1], sys.argv[2]; STEPS = sys.argv[3:] or ["158", "159", "burst"]
CLS = [AsyncOpenAI(base_url=u, api_key=os.environ.get("JUDGE_KEY", "EMPTY"), timeout=900, max_retries=0) for u in URL.split(",")]   # several URLs = round-robin replicas
NTEAMS = int(os.environ.get("NTEAMS", "256"))          # 128 = the 512-agent batch: a random half of the step's real finish times
MAXC = int(os.environ.get("MAXC", "8000"))              # 0 = judge sees the full generation
ITEMS = [json.loads(l) for l in open(os.path.join(H, "data", os.environ.get("ITEMS", "items_final.jsonl")))]; ARR = json.load(open(os.path.join(H, "data", "arrivals.json")))
item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
SCHEMA = {"type": "object", "properties": {str(i): item for i in range(1, 5)}, "required": [str(i) for i in range(1, 5)]}


async def call(it, delay, t0, cl):
    await asyncio.sleep(max(0, delay - (time.time() - t0)))
    rs = it["responses"] if not MAXC else [r[:MAXC] + ("\n...[truncated]" if len(r) > MAXC else "") for r in it["responses"]]; sp, up = _m.math_cluster_fn(it["problem"], rs)
    ts = time.time(); ok = False; tin = tout = 0
    for _ in range(2):
        try:
            r = await cl.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": f"[request {random.getrandbits(64):016x}]\n{sp}{TEAM_RULES}\n\n{up}"}], temperature=0.0, max_tokens=3072,
                                                 response_format={"type": "json_schema", "json_schema": {"name": "clusters", "schema": SCHEMA}},
                                                 extra_body={"chat_template_kwargs": {"enable_thinking": False}})
            d = json.loads(r.choices[0].message.content); [int(d[str(i)]["cluster_id"]) for i in range(1, 5)]; ok = True; tin, tout = r.usage.prompt_tokens, r.usage.completion_tokens; break
        except Exception as e:
            err = repr(e)[:150]; print("ERR", err, flush=True)
    return dict(issue=ts - t0, done=time.time() - t0, lat=time.time() - ts, ok=ok, tin=tin, tout=tout)


async def main():
    rng = random.Random(0)
    for s in STEPS:
        arr = [0.0] * NTEAMS if s == "burst" else sorted(rng.sample(ARR[s], NTEAMS)); base = min(arr); arr = [a - base for a in arr]
        its = [rng.choice(ITEMS) for _ in arr]; t0 = time.time()
        R = await asyncio.gather(*(call(it, a, t0, CLS[k % len(CLS)]) for k, (it, a) in enumerate(zip(its, arr))))
        lat = sorted(r["lat"] for r in R); q = lambda p: lat[int(p * (len(lat) - 1))]
        last_arr = max(arr); last_done = max(r["done"] for r in R)
        print(json.dumps(dict(step=s, teams=len(R), arrival_window_s=round(last_arr, 1), failed=sum(not r["ok"] for r in R),
                              latency_p50=round(q(.5), 1), latency_p90=round(q(.9), 1), latency_max=round(lat[-1], 1),
                              added_to_step_s=round(last_done - last_arr, 1), mean_in=sum(r["tin"] for r in R) // len(R), mean_out=sum(r["tout"] for r in R) // len(R))), flush=True)
        await asyncio.sleep(20)
asyncio.run(main())
