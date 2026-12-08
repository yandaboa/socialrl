"""Offline diversity of saved RL evaluation transcripts, with the training judge (same rubric and input as verl_s3/s3_agent_loop.py:
JUDGE_STRICT=2, the full text of each agent). Needed for arms trained without a judge (any_len), and gives every arm the same count:
distinct approaches among the correct solutions of a team.

Usage: S3_JUDGE_STRICT=2 CLUSTER_PROMPTS=../cluster_prompts.py python3 rl_diversity.py SAMPLES_DIR OUT.jsonl --steps 0,50,100 --urls http://127.0.0.1:8100/v1,...
"""
import argparse, asyncio, collections, glob, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "async_rl")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from openai import AsyncOpenAI
from rl_judge import cluster_one, JudgeFailed
from gen_sync import SUFFIX

ap = argparse.ArgumentParser(); ap.add_argument("samples"); ap.add_argument("out"); ap.add_argument("--steps", required=True); ap.add_argument("--urls", required=True)
ap.add_argument("--kind", default="val"); ap.add_argument("--conc", type=int, default=24)
a = ap.parse_args()


async def main():
    steps = {int(s) for s in a.steps.split(",")}
    done = {(r["step"], r["uid"]) for r in map(json.loads, open(a.out))} if os.path.exists(a.out) else set()
    files = [f for f in sorted(glob.glob(f"{a.samples}/{a.kind}_step*_*.json")) if int(re.search(r"_step(\d+)_", f).group(1)) in steps]
    cls = [(AsyncOpenAI(base_url=u, api_key="EMPTY", timeout=600), asyncio.Semaphore(a.conc)) for u in a.urls.split(",")]
    out = open(a.out, "a")

    async def one(i, f):
        d = json.load(open(f))
        if (d["step"], d["uid"]) in done: return
        texts = [x["text"] or "" for x in d["agents"]]; sc = [int(x["correct"]) for x in d["agents"]]
        cl = await cluster_one(*cls[i % len(cls)], d["problem"] + "\n" + SUFFIX, texts, "judge")
        row = {"step": d["step"], "uid": d["uid"], "correct": sc, "clusters": list(cl), "judge_fail": int(isinstance(cl, JudgeFailed)),
               "logged_clusters": [x["cluster"] for x in d["agents"]], "logged_cc": d["clusters_correct"], "judged_in_training": d["judged"],
               "tokens": d["gen_tokens"], "stop": d["stop"]}
        out.write(json.dumps(row) + "\n"); out.flush()
    await asyncio.gather(*(one(i, f) for i, f in enumerate(files)))
    rows = [json.loads(l) for l in open(a.out)]; by = collections.defaultdict(list)
    for r in rows: by[r["step"]].append(r)
    m = lambda xs: round(sum(xs) / max(1, len(xs)), 3)
    for s in sorted(by):
        g = by[s]; cc = [len({c for c, k in zip(r["clusters"], r["correct"]) if k and c != 100}) for r in g]
        al = [len({c for c in r["clusters"] if c != 100}) for r in g]; nc = [sum(r["correct"]) for r in g]
        g2 = [c for c, n in zip(cc, nc) if n >= 2]
        print(json.dumps({"step": s, "teams": len(g), "any": m([n > 0 for n in nc]), "n_correct": m(nc), "distinct_correct": m(cc), "distinct_correct_given_2plus": m(g2), "n_2plus": len(g2),
                          "distinct_all": m(al), "poly_no_len": m([n / 4 * c / 4 for n, c in zip(nc, cc)]), "deg100": m([c == 100 for r in g for c in r["clusters"]]),
                          "judge_fail": sum(r["judge_fail"] for r in g), "logged_cc": m([r["logged_cc"] for r in g])}))

asyncio.run(main())
