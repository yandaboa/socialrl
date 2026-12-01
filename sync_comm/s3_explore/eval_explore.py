"""Evaluate a served policy on held-out search trees (paper Appendix M; spec section 9).

  python eval_explore.py --tokenizer DIR --url http://127.0.0.1:8300/v1[,http://...] --cond comm|nocomm|drop --depth 2|3 --out DIR
                         [--split eval] [--seeds 4101,4102,4103,4104,4105,4106] [--trees 32] [--agents 4] [--temperature 0.7]

Conditions (same trees, seeds, per-agent allowance and termination rule in all of them):
  comm     the team as trained: messaging tools and the collaboration prompt
  nocomm   the paper's communication-off control and the best-of-N protocol for solo policies: the messaging text and tools are
           removed from the prompt (this changes the prompt as well as delivery), N explorers search independently, and the
           population succeeds when any of them reaches the exit
  drop     delivery-drop control: prompt and tools unchanged, but no message ever reaches an inbox

One attempt per tree per evaluation seed; names are redrawn in every episode. Episodes that end in an infrastructure failure
are rerun (up to 2 times) and reported separately, never counted as task failures. Output: OUT/episodes.jsonl (full native
histories, environment and mailbox logs), OUT/metrics.jsonl (one line per episode), OUT/summary.json and a table on stdout
(mean and standard error over the seed means)."""
import argparse
import asyncio
import collections
import json
import os
import time

import httpx
from transformers import AutoTokenizer

import tree_env as te
from episode import ALLOWANCE, CHUNK, CONTEXT, run_model
from metrics import aggregate, episode_metrics, mean_se

SHOW = ("success", "efficiency", "tokens_team", "moves_team", "invalid_rate", "unique_rooms", "room_overlap", "leaf_overlap", "first_unique", "exit_door_covered", "messages", "claims",
        "reports", "n_read_messages", "read_share", "template_share", "dup_claim_rate", "claim_followed_rate", "informed_entry_share", "avoid_rate", "false_report_rate", "retreat_rate",
        "agents_idle", "agents_out_of_budget", "progress", "distinct_exits", "n_submit")


def make_gen(cl, model, temperature, sem):
    async def gen(ids, max_tokens, seed):
        body = {"model": model, "prompt": ids, "max_tokens": int(max_tokens), "temperature": temperature, "top_p": 1.0, "seed": int(seed), "stop": ["</tool_call>"],
                "include_stop_str_in_output": True, "return_token_ids": True, "skip_special_tokens": False}
        err = None
        for attempt in range(5):
            try:
                async with sem:
                    r = await cl.post("/completions", json=body)
                r.raise_for_status()
                c = r.json()["choices"][0]
                stop = "tool" if c.get("stop_reason") == "</tool_call>" else ("eos" if c.get("finish_reason") == "stop" else "length")
                return c["token_ids"], stop
            except asyncio.CancelledError:
                raise
            except Exception as e:      # noqa: BLE001
                err = e
                await asyncio.sleep(1 + 2 * attempt)
        raise RuntimeError(f"generation failed after retries: {err!r}")
    return gen


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokenizer", required=True); ap.add_argument("--url", default="http://127.0.0.1:8300/v1"); ap.add_argument("--cond", default="comm", choices=["comm", "nocomm", "drop"])
    ap.add_argument("--depth", type=int, default=3); ap.add_argument("--split", default="eval", choices=["train", "dev", "eval"]); ap.add_argument("--trees", type=int, default=32)
    ap.add_argument("--seeds", default="4101,4102,4103,4104,4105,4106"); ap.add_argument("--agents", type=int, default=4); ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--allowance", type=int, default=ALLOWANCE); ap.add_argument("--context", type=int, default=CONTEXT); ap.add_argument("--chunk", type=int, default=CHUNK)
    ap.add_argument("--exits", default="1", help="exit dead ends per tree: 1 (default), an integer, or all"); ap.add_argument("--math", default="", help="setting B: JSON for Tree(math=...)"); ap.add_argument("--finish-all", action="store_true", help="do not stop at the first exit: every explorer runs until it exits or is out of allowance"); ap.add_argument("--episodes-in-flight", type=int, default=24, help="per server"); ap.add_argument("--out", required=True); ap.add_argument("--label", default="")
    a = ap.parse_args()
    tok = AutoTokenizer.from_pretrained(a.tokenizer)
    os.makedirs(a.out, exist_ok=True)
    urls = a.url.split(",")
    clients = [httpx.AsyncClient(base_url=u, timeout=httpx.Timeout(900, connect=30), limits=httpx.Limits(max_connections=1024)) for u in urls]
    gens = []
    for cl in clients:
        model = (await cl.get("/models")).json()["data"][0]["id"]
        gens.append(make_gen(cl, model, a.temperature, asyncio.Semaphore(a.episodes_in_flight * a.agents)))
    slots = [asyncio.Semaphore(a.episodes_in_flight) for _ in urls]
    trees = te.pool(a.depth, a.split, a.trees, exits=a.exits if a.exits == "all" else int(a.exits), math=json.loads(a.math) if a.math else None)
    seeds = [int(s) for s in a.seeds.split(",")]
    comm, drop = a.cond != "nocomm", a.cond == "drop"
    fe, fm = open(os.path.join(a.out, "episodes.jsonl"), "w"), open(os.path.join(a.out, "metrics.jsonl"), "w")
    per_seed, infra, t0, done = collections.defaultdict(list), [], time.time(), [0]

    async def one(j, seed, ti):
        s = j % len(urls)
        async with slots[s]:
            for attempt in range(3):
                rec = await run_model(tok, gens[s], trees[ti], f"eval/{seed}/{a.split}/d{a.depth}/{ti:04d}" + (f"/retry{attempt}" if attempt else ""), n_agents=a.agents, comm=comm, drop=drop,
                                      allowance=a.allowance, context=a.context, chunk=a.chunk, finish_all=a.finish_all)
                if rec["termination"] != "infra_failure":
                    break
                infra.append({"seed": seed, "tree": ti, "attempt": attempt, "error": rec["error"]})
        rec.update(eval_seed=seed, tree_index=ti, cond=a.cond, split=a.split)
        m = episode_metrics(rec, trees[ti], a.allowance)
        m.update(eval_seed=seed, tree_index=ti, wall_s=rec["wall_s"])
        if rec["termination"] != "infra_failure":
            per_seed[seed].append(m)
        fe.write(json.dumps(rec) + "\n"); fm.write(json.dumps(m) + "\n"); fe.flush(); fm.flush()
        done[0] += 1
        if done[0] % 16 == 0:
            print(f"  {done[0]} episodes, {time.time() - t0:.0f} s", flush=True)

    await asyncio.gather(*(one(j, seed, ti) for j, (seed, ti) in enumerate((s, t) for s in seeds for t in range(len(trees)))))
    aggs = {s: aggregate(per_seed[s], a.allowance) for s in seeds if per_seed[s]}
    summary = {"label": a.label, "cond": a.cond, "depth": a.depth, "split": a.split, "agents": a.agents, "seeds": seeds, "trees": len(trees), "temperature": a.temperature, "allowance": a.allowance, "exits": a.exits,
               "episodes": sum(len(v) for v in per_seed.values()), "infra_failures": infra, "wall_s": round(time.time() - t0), "metrics": {}}
    for k in SHOW:
        mu, se = mean_se([aggs[s][k] for s in aggs])
        summary["metrics"][k] = {"mean": mu, "se": se, "by_seed": [aggs[s][k] for s in aggs]}
    summary["first_door_share"] = [sum(aggs[s]["first_door_share"][i] for s in aggs) / len(aggs) for i in range(3)] if aggs else None
    allm = [m for s in seeds for m in per_seed[s]]
    pooled = aggregate(allm, a.allowance) if allm else {}
    summary["agents_exited"] = pooled.get("agents_exited"); summary["math"] = a.math; summary["finish_all"] = a.finish_all
    if "family" in pooled:
        summary["family"], summary["families_first"], summary["families_exited"] = pooled["family"], pooled["families_first"], pooled["families_exited"]
        print("  families: " + "; ".join(f"{f}: first {v['first_share']:.2f}, exited {v['exited_share']:.2f}, answers right {v['answer_acc']:.2f} (n={v['answers']})" for f, v in pooled["family"].items()) + f"; explorers exited per team {pooled['agents_exited']:.2f}")
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    print(f"{a.label or a.cond}: depth {a.depth}, {a.split}, N={a.agents}, {summary['episodes']} episodes ({len(infra)} infrastructure failures), {summary['wall_s']} s")
    for k in SHOW:
        v = summary["metrics"][k]
        print(f"  {k:22s} {v['mean']:.3f} ± {v['se']:.3f}")
    print("  first-door share       " + " / ".join(f"{x:.2f}" for x in summary["first_door_share"]))


if __name__ == "__main__":
    asyncio.run(main())
