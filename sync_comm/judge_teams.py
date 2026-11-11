"""Cluster every team of 8 solutions with the training judge (same prompt/parser as training).
Usage: python judge_teams.py PKL OUT_JSON [N_KEEP]
For independent-sample pkls (from passk_eval) the first N_KEEP texts are split into consecutive teams of 8.
Requires JUDGE_BASE_URL/JUDGE_MODEL/... env and PYTHONPATH=/root/work/polyepo_fast."""
import asyncio, json, os, pickle, sys
from verl.trainer.ppo.diversity_judge import fetch_all_cluster_assignments_async

SUFFIX = "Please reason step by step, and put your final answer within \\boxed{{}}."


def main():
    pkl, out = sys.argv[1], sys.argv[2]
    keep = int(sys.argv[3]) if len(sys.argv) > 3 else None
    data = pickle.load(open(pkl, "rb"))
    jobs, meta = [], []
    for r in data:
        texts = r["texts"][:keep] if keep else r["texts"]
        ctx = r["problem"] + "\n" + SUFFIX if "problem" in r else None
        if ctx is None:  # passk_eval pkl: rebuild the training-style context from the prompt file
            ctx = PROBLEMS[(r["set"], r["idx"])]
        n = r.get("n", 8)
        lim = int(os.environ.get("JUDGE_TRUNC_CHARS", "0")) or (12000 if n <= 8 else 6000)   # keep 8 (16) responses inside the judge context; the method is decided early
        texts = [(x if len(x) <= lim else x[:lim] + "\n...[truncated]") for x in texts]
        for t in range(len(texts) // n):
            jobs.append({"context": ctx, "responses": texts[t * n:(t + 1) * n], "prompt_id": f"{r['idx']}_{t}"})
            meta.append((r["set"], r["idx"], t))
    print("judging", len(jobs), "teams", flush=True)
    clusters = asyncio.run(fetch_all_cluster_assignments_async(jobs))
    res = {}
    for (s, idx, t), c in zip(meta, clusters):
        res.setdefault(str(idx), {})[str(t)] = c
    json.dump(res, open(out, "w"))
    print("saved", out)


PROBLEMS = {}
if __name__ == "__main__":
    import re
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base")
    for r in json.load(open("/root/work/passk_eval/prompts.json")):
        PROBLEMS[(r["set"], r["idx"])] = tok.decode(r["prompt_ids"], skip_special_tokens=True).strip()
    main()
