"""Judge test items from the H200 pass@K transcripts (the 88 problems DeepSeek read, team 0, five checkpoints): raw text as in training, and
'mask' = protocol text stripped and claimed method names hidden (results/s3_math/h200_dec19/transcripts/judge_replay.py). items.jsonl in judge_bench format."""
import json, os, re, sys
SC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T = f"{SC}/results/s3_math/h200_dec19/transcripts"
src = open(f"{T}/judge_replay.py").read(); ns = {"re": re}; exec(src[src.index("def strip(t):"):src.index("async def api_cluster")], ns)
sys.path.insert(0, SC); from gen_sync import SUFFIX
D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk"); want = {r["id"] for r in map(json.loads, open(f"{T}/reads.jsonl"))}
with open(f"{SC}/judge_endpoint/items.jsonl", "w") as o:
    for t in ("h_sft", "h_poly100", "h_poly200", "h_any100", "h_any200"):
        for l in open(f"{D}/{t}/polaris_test.jsonl"):
            if '"team": 0,' not in l[:80]: continue
            r = json.loads(l)
            if r["id"] not in want: continue
            for v in ("raw", "mask"): o.write(json.dumps({"id": f"{t}|{r['id']}|{v}", "problem": r["problem"] + "\n" + SUFFIX, "responses": ns["view"](r, v), "correct": [int(a["correct"]) for a in r["agents"]]}) + "\n")
