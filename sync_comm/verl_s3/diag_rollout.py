"""Where does s^3 team rollout time go?  Runs S3Rollout (HTTP, same harness as RL) on K Polaris teams against one vLLM
server and records every completion call (wall time, prompt len, new tokens), team timeline, and the server's prefix-cache
counters.  Usage: python diag_rollout.py --url http://127.0.0.1:8302/v1 --teams 16 [--piece 1024] [--plain]
--plain: same problems/agents but one single-shot generation per agent (max_tokens=allowance), the no-protocol baseline."""
import argparse, asyncio, json, os, random, re, sys, time
import httpx
S = "/workspace/sync_comm"; sys.path[:0] = [S, S + "/async_rl"]
from transformers import AutoTokenizer
from s3_rollout import S3Rollout

ap = argparse.ArgumentParser()
ap.add_argument("--url", required=True)
ap.add_argument("--teams", type=int, default=16)
ap.add_argument("--piece", type=int, default=1024)
ap.add_argument("--allowance", type=int, default=6144)
ap.add_argument("--plain", action="store_true")
ap.add_argument("--out", default="/workspace/s3verl/bench/diag.json")
args = ap.parse_args()

tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B")
rows = [json.loads(l) for l in open("/workspace/data/polaris/polaris-data-53K.jsonl")]
random.Random(1).shuffle(rows)
probs = [r["problem"].strip() for r in rows[: args.teams]]
calls = []


class Timed(S3Rollout):
    async def complete(self, cl, ids, max_tokens, seed, stop):
        t0 = time.time()
        r = await super().complete(cl, ids, max_tokens, seed, stop)
        calls.append({"t0": t0, "dt": time.time() - t0, "prompt": len(ids), "new": len(r[0]), "fin": r[2]})
        return r

    async def complete_stream(self, cl, ids, max_tokens, seed, stop, cut):
        t0 = time.time()
        r = await super().complete_stream(cl, ids, max_tokens, seed, stop, cut)
        calls.append({"t0": t0, "dt": time.time() - t0, "prompt": len(ids), "new": len(r[0]), "fin": r[2], "stream": True})
        return r


async def metrics(cl):
    root = args.url.rstrip("/")[:-3]
    t = (await cl.get(root + "/metrics")).text
    out = {}
    for k in ("vllm:prefix_cache_queries_total", "vllm:prefix_cache_hits_total", "vllm:prompt_tokens_total", "vllm:generation_tokens_total"):
        m = re.search(re.escape(k) + r"\{[^}]*\} ([0-9.e+]+)", t)
        out[k.split(":")[1]] = float(m[1]) if m else None
    return out


async def main():
    ro = Timed(tok, [args.url], "policy", gen_tokens=args.allowance, resp_max=12288, teams_inflight=10_000, seed=0, piece=args.piece)
    async with httpx.AsyncClient(timeout=60) as cl:
        m0 = await metrics(cl)
    t0 = time.time()
    if args.plain:
        from s3_rollout import system_prompt, TOOLS
        from gen_sync import SUFFIX

        async def one(p, j):
            pr = tok.apply_chat_template([{"role": "system", "content": system_prompt(f"agent_{j}", args.allowance, 16384)}, {"role": "user", "content": f"{p}\n\n{SUFFIX}"}],
                                         tokenize=False, add_generation_prompt=True, enable_thinking=False, tools=TOOLS)
            return await ro.complete(ro.clients[0], ro.enc(pr), args.allowance, j, [])
        await asyncio.gather(*(one(p, j) for p in probs for j in range(8)))
        team_times = []
    else:
        async def team(k, p):
            ts = time.time(); r = await ro.run_team(k, p, 8, 1000 * k); return time.time() - ts, r
        res = await asyncio.gather(*(team(k, p) for k, p in enumerate(probs)))
        team_times = [t for t, _ in res]
    wall = time.time() - t0
    async with httpx.AsyncClient(timeout=60) as cl:
        m1 = await metrics(cl)
    d = {k: (m1[k] - m0[k]) if m1[k] is not None and m0[k] is not None else None for k in m0}
    gen = sum(c["new"] for c in calls)
    summ = {"mode": "plain" if args.plain else f"s3 piece={args.piece} stream={Timed.stream_pieces}", "teams": args.teams, "wall": round(wall, 1), "calls": len(calls), "gen_tokens": gen,
            "gen_tok_per_s": round(gen / wall), "prompt_tokens_sent": sum(c["prompt"] for c in calls),
            "prefix_hit_rate": round(d["prefix_cache_hits_total"] / d["prefix_cache_queries_total"], 3) if d.get("prefix_cache_queries_total") else None,
            "server_prompt_tokens": d["prompt_tokens_total"], "server_gen_tokens": d["generation_tokens_total"],
            "team_time_max": round(max(team_times), 1) if team_times else None, "team_time_p50": round(sorted(team_times)[len(team_times) // 2], 1) if team_times else None,
            "call_dt_mean": round(sum(c["dt"] for c in calls) / len(calls), 2), "ms_per_tok_in_calls": round(1000 * sum(c["dt"] for c in calls) / max(1, gen), 1)}
    print("SUMMARY", json.dumps(summ), flush=True)
    json.dump({"summary": summ, "calls": calls}, open(args.out, "w"))

asyncio.run(main())
