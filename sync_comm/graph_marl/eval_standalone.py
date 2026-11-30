"""Evaluate a model served by a plain vLLM server on the eval mazes (no trainer): pretrained baselines, harness tests.
Usage: python eval_standalone.py A|B --model-path DIR [--url http://127.0.0.1:8200/v1] [--n 64] [--agents 4] [--think] [--comm] [--out DIR] [--splits d1,d9]
Writes OUT/teams.jsonl (one line per team: split, metrics, per-agent summaries) and OUT/samples/*.json (first transcripts per split)."""
import argparse, asyncio, collections, json, os, time
import httpx
from transformers import AutoTokenizer
from harness import run_team
from specs import val_specs

ap = argparse.ArgumentParser()
ap.add_argument("exp"); ap.add_argument("--model-path", required=True); ap.add_argument("--url", default="http://127.0.0.1:8200/v1"); ap.add_argument("--n", type=int, default=64)
ap.add_argument("--agents", type=int, default=4); ap.add_argument("--think", action="store_true"); ap.add_argument("--comm", action="store_true"); ap.add_argument("--out", default="")
ap.add_argument("--splits", default=""); ap.add_argument("--math-params", default="", help="JSON overriding operand ranges, e.g. {\"mul\": {\"lo\": 2, \"hi\": 30}}"); ap.add_argument("--concurrency", type=int, default=48); ap.add_argument("--resp-cap", type=int, default=0); ap.add_argument("--temperature", type=float, default=1.0)
a = ap.parse_args()
tok = AutoTokenizer.from_pretrained(a.model_path)
STRAT = "family" if a.exp == "B" else "terminal"
KEYS = ("team_success", "mean_success", "coverage", "uniq_terminals", "uniq_branches", "reached_terminal", "invalid", "bad_calls", "gen_tokens", "turns", "overlap", "gates_solved", "gates_wrong")


async def main():
    cl = httpx.AsyncClient(base_url=a.url, timeout=httpx.Timeout(600, connect=30), limits=httpx.Limits(max_connections=1024))
    model = (await cl.get("/models")).json()["data"][0]["id"]
    sem = asyncio.Semaphore(a.concurrency)

    async def gen(key, ids, max_tokens):
        body = {"model": model, "prompt": ids, "max_tokens": int(max_tokens), "temperature": a.temperature, "top_p": 1.0, "stop": ["</tool_call>"], "include_stop_str_in_output": True, "return_token_ids": True}
        for attempt in range(5):
            try:
                r = await cl.post("/completions", json=body); r.raise_for_status(); break
            except Exception:
                if attempt == 4: raise
                await asyncio.sleep(1 + 2 * attempt)
        c = r.json()["choices"][0]
        return c["token_ids"], [0.0] * len(c["token_ids"])

    specs = [(s, sp) for s, sp in val_specs(a.exp, a.n, think=a.think, math_params=json.loads(a.math_params) if a.math_params else None) if not a.splits or s in a.splits.split(",")]
    resp_cap = a.resp_cap or (8192 if a.think or a.exp == "B" else 2048)
    if a.out:
        os.makedirs(os.path.join(a.out, "samples"), exist_ok=True)
    saved, agg, t0 = collections.Counter(), collections.defaultdict(lambda: collections.defaultdict(list)), time.time()
    fam = collections.defaultdict(lambda: collections.defaultdict(list)); branch_pick = collections.defaultdict(collections.Counter)
    fout = open(os.path.join(a.out, "teams.jsonl"), "w") if a.out else None

    async def one(i, split, spec):
        async with sem:
            r = await run_team(tok, gen, spec, N=a.agents, key=f"e{i}", think=a.think, comm=a.comm, resp_cap=resp_cap, strategy=STRAT)
        for k in KEYS:
            agg[split][k].append(r["team"][k])
        for ag in r["agents"]:
            branch_pick[split][ag["family"] or "none"] += 1
            for f in ag["solved"]: fam[split][f].append(1)
            for f in ag["wrong"]: fam[split][f].append(0)
        if fout:
            fout.write(json.dumps({"split": split, "seed": spec["seed"], **r["team"], "agents": [{k: v for k, v in ag.items() if k not in ("seq", "mask", "lps", "transcript")} for ag in r["agents"]]}) + "\n")
            if saved[split] < 4:
                saved[split] += 1
                json.dump({"split": split, "spec": spec, "team": r["team"], "messages": r["messages"], "agents": [{k: v for k, v in ag.items() if k not in ("seq", "mask", "lps")} for ag in r["agents"]]},
                          open(os.path.join(a.out, "samples", f"{split}_{spec['seed']}.json"), "w"), indent=1)

    await asyncio.gather(*(one(i, s, sp) for i, (s, sp) in enumerate(specs)))
    m = lambda xs: sum(xs) / max(1, len(xs))
    print(f"{len(specs)} teams of {a.agents} in {time.time() - t0:.0f} s; think={a.think} comm={a.comm}")
    print("| split | team success | agent success | successful strategies / min(N,S) | unique terminals | unique branches | reached a terminal | invalid actions/agent | unparsed calls/agent | tokens/agent | turns/agent | path overlap |\n|" + "---|" * 12)
    for s, d in agg.items():
        print(f"| {s} | {m(d['team_success']):.3f} | {m(d['mean_success']):.3f} | {m(d['coverage']):.3f} | {m(d['uniq_terminals']):.2f} | {m(d['uniq_branches']):.2f} | {m(d['reached_terminal']):.3f} | {m(d['invalid']):.2f} | {m(d['bad_calls']):.2f} | {m(d['gen_tokens']):.0f} | {m(d['turns']):.1f} | {m(d['overlap']):.3f} |")
    if a.exp == "B":
        print("\n| split | door attempts correct: " + " | ".join(f"{f}" for f in ("add", "mul", "mod")) + " | final branch family share: add | mul | mod | none |\n|" + "---|" * 8)
        for s in agg:
            tot = sum(branch_pick[s].values())
            print(f"| {s} | " + " | ".join(f"{m(fam[s][f]):.2f} (n={len(fam[s][f])})" for f in ("add", "mul", "mod")) + " | " + " | ".join(f"{branch_pick[s][f] / tot:.2f}" for f in ("add", "mul", "mod", "none")) + " |")
asyncio.run(main())
