"""Would hiding method names, or a stronger judge, fix the approach count? Offline replay on saved pass@K teams (the 88 problems of
reads.jsonl, team 0): the training rubric (rl_judge.cluster_one, JUDGE_STRICT=2) with
  raw    the agent's full text, as in training
  strip  protocol text removed: the "Possible methods" list, "Read:" notes, keep/switch sentences, "Method:" lines, tool calls
  mask   strip + every method name claimed on the team's board (2+ words) replaced by "[method]"
judged by the training judge (Qwen3-4B-Instruct, local) and by DeepSeek with the same rubric. Output: judge_replay.jsonl.
Usage: S3_JUDGE_STRICT=2 CLUSTER_PROMPTS=<sync_comm>/cluster_prompts.py python judge_replay.py local|api"""
import asyncio, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.abspath(os.path.join(HERE, "../../../.."))
os.environ.setdefault("S3_JUDGE_STRICT", "2"); os.environ.setdefault("CLUSTER_PROMPTS", f"{SC}/cluster_prompts.py")
sys.path.insert(0, f"{SC}/async_rl"); sys.path.insert(0, SC)
import rl_judge
from rl_judge import cluster_one, JudgeFailed
from gen_sync import SUFFIX
from openai import AsyncOpenAI
D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk"); WHO = sys.argv[1]
PLAN = {"local": [("h_poly200", "raw"), ("h_poly200", "strip"), ("h_poly200", "mask"), ("h_sft", "raw"), ("h_sft", "mask"), ("h_any200", "raw"), ("h_any200", "mask")],
        "api": [("h_poly200", "raw"), ("h_poly200", "mask"), ("h_sft", "raw"), ("h_any200", "raw")]}[WHO]
want = {r["id"] for r in map(json.loads, open(f"{HERE}/reads.jsonl"))}

def strip(t):
    t = re.sub(r"<tool_call>.*?</tool_call>", "", t, flags=re.S)
    t = re.sub(r"^Possible methods:\n(?:\s*\d+\..*\n?)+", "", t, flags=re.M)
    keep = [l for l in t.split("\n") if not re.match(r"\s*(Read:|Method:|CLAIM:|REPORT:)", l)
            and not re.search(r"so I (keep|switch)|I switch to a method|has claimed the same|None of these is my method|hasn't been reported|I continue with my own method", l)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()

def names(r):
    out = set()
    for m in r["log"]:
        x = re.sub(r"^(CLAIM|REPORT):\s*", "", m["text"]).split("|")[0].strip()
        if len(x.split()) >= 2 and len(x) >= 8: out.add(x)
    return sorted(out, key=len, reverse=True)

def view(r, variant):
    ts = [a["text"] or "" for a in r["agents"]]
    if variant == "raw": return ts
    ts = [strip(t) for t in ts]
    if variant == "mask":
        for n in names(r): ts = [re.sub(re.escape(n), "[method]", t, flags=re.I) for t in ts]
    return ts

async def api_cluster(cl, sem, context, texts):
    sp, up = rl_judge.math_cluster_fn(context, texts); sp += rl_judge.TEAM_RULES_V2
    q = f"{sp}\n\n{up}\n\nReply with JSON only: " + '{"1": {"cluster_id": <int>}, "2": {"cluster_id": <int>}, "3": {"cluster_id": <int>}, "4": {"cluster_id": <int>}}'
    async with sem:
        for _ in range(3):
            try:
                x = await cl.chat.completions.create(model="openrelay/deepseek-v4.1-flash-abliterated", messages=[{"role": "user", "content": q}], temperature=0, max_tokens=16000)
                j = json.loads(re.search(r"\{.*\}", x.choices[0].message.content or "", re.S).group(0)); return [int(j[str(i)]["cluster_id"]) for i in range(1, 5)]
            except Exception as e: err = e; await asyncio.sleep(3)
    return None

async def main():
    out_path = f"{HERE}/judge_replay.jsonl"; done = {(r["judge"], r["tag"], r["variant"], r["id"]) for r in map(json.loads, open(out_path))} if os.path.exists(out_path) else set()
    out = open(out_path, "a"); rows = {}
    for t in {t for t, _ in PLAN}:
        for l in open(f"{D}/{t}/polaris_test.jsonl"):
            r = json.loads(l)
            if r["team"] == 0 and r["id"] in want: rows[(t, r["id"])] = r
    if WHO == "local": cls = [(AsyncOpenAI(base_url=f"http://127.0.0.1:{p}/v1", api_key="EMPTY", timeout=900), asyncio.Semaphore(16)) for p in (8100, 8101)]
    else:
        key = [l.split("=", 1)[1].strip().strip('"') for l in open(os.path.expanduser("~/socialrl/polyepo/.env")) if l.startswith("OPENRELAY_API_KEY=")][0]
        cls = [(AsyncOpenAI(base_url="https://inference.openrelay.inc/v1", api_key=key, timeout=600), asyncio.Semaphore(48))]
    async def one(k, t, v, i):
        if (WHO, t, v, i) in done: return
        r = rows[(t, i)]; texts = view(r, v); ctx = r["problem"] + "\n" + SUFFIX; c, s = cls[k % len(cls)]
        cl = await (cluster_one(c, s, ctx, texts, "judge") if WHO == "local" else api_cluster(c, s, ctx, texts))
        if cl is None or isinstance(cl, JudgeFailed): print("fail", t, v, i, flush=True); return
        out.write(json.dumps({"judge": WHO, "tag": t, "variant": v, "id": i, "clusters": list(cl), "correct": [int(a["correct"]) for a in r["agents"]],
                              "chars": [len(x) for x in texts], "masked": sum(x.count("[method]") for x in texts)}) + "\n"); out.flush()
    jobs = [(t, v, i) for t, v in PLAN for (tt, i) in sorted(rows) if tt == t]
    await asyncio.gather(*(one(k, *j) for k, j in enumerate(jobs))); print("done", WHO, sum(1 for _ in open(out_path)), flush=True)
asyncio.run(main())
