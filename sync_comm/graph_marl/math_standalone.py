"""Standalone arithmetic capability check (EXPERIMENT_SPEC.md section 4, "Capability Evaluation"): ask the door challenges as plain
questions, outside the maze, and report accuracy per family and operand level. Same generators and verifier as the maze doors.
Usage: python math_standalone.py --model-path DIR [--url http://127.0.0.1:8200/v1] [--n 200] [--levels train,ood] [--math-params JSON] [--think]"""
import argparse, asyncio, json, random
import httpx
from transformers import AutoTokenizer
from graph_env import FAMILIES, MATH_PARAMS, make_problem, parse_int

ap = argparse.ArgumentParser()
ap.add_argument("--model-path", required=True); ap.add_argument("--url", default="http://127.0.0.1:8200/v1"); ap.add_argument("--n", type=int, default=200)
ap.add_argument("--levels", default="train,ood"); ap.add_argument("--math-params", default=""); ap.add_argument("--think", action="store_true"); ap.add_argument("--max-tokens", type=int, default=320)
a = ap.parse_args()
tok = AutoTokenizer.from_pretrained(a.model_path)
SYS = "Compute the result. You may work it out briefly, then give the final integer on the last line as: ANSWER: <integer>"


async def main():
    cl = httpx.AsyncClient(base_url=a.url, timeout=600, limits=httpx.Limits(max_connections=128)); model = (await cl.get("/models")).json()["data"][0]["id"]
    sem = asyncio.Semaphore(96)

    async def ask(q, ans):
        ids = tok.apply_chat_template([{"role": "system", "content": SYS}, {"role": "user", "content": f"Compute {q}."}], add_generation_prompt=True, tokenize=False, enable_thinking=a.think)
        async with sem:
            r = await cl.post("/completions", json={"model": model, "prompt": ids, "max_tokens": a.max_tokens * (4 if a.think else 1), "temperature": 1.0})
        t = r.json()["choices"][0]["text"].split("</think>")[-1]
        got = parse_int(t.split("ANSWER")[-1]) if "ANSWER" in t else None
        return int(got == ans)

    over = json.loads(a.math_params) if a.math_params else {}
    print("| level | family | operand ranges | accuracy |\n|---|---|---|---|")
    for lvl in a.levels.split(","):
        for fam in FAMILIES:
            p = over.get(fam, MATH_PARAMS[lvl][fam]) if lvl == "train" else MATH_PARAMS[lvl][fam]
            rng = random.Random(f"{lvl}-{fam}")
            res = await asyncio.gather(*(ask(*make_problem(fam, rng, p)) for _ in range(a.n)))
            print(f"| {lvl} | {fam} | {p} | {sum(res) / len(res):.3f} |")
asyncio.run(main())
