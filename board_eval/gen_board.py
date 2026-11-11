"""Zero-training communication test: forced board protocol.

Usage: python gen_board.py MODEL PROMPTS_JSON EVAL_SET COND TEAMS OUT_PKL
COND:
  private  plan turn (<=100 tokens) then solve turn; the solver sees only its own plan.
  board    plans are posted sequentially (solver i sees plans 1..i-1), then every solver
           sees all 8 plans while solving.
Output rows: set, idx, gt, cond, teams, plans[T*8], texts[T*8], lens[T*8]; sample t*8+i is solver i of team t.
"""
import json, os, pickle, re, sys
from vllm import LLM, SamplingParams
from transformers import AutoTokenizer

N = 8
TEAM = ("You are solver {i} of a team of {n} solvers working on this problem in parallel. The team scores highest when "
        "its solvers find correct solutions by DIFFERENT methods, so the team wants to spread its bets across "
        "approaches rather than all trying the same one.")
SUFFIX = "Please reason step by step, and put your final answer within \\boxed{{}}."


def problem_text(tok, ids):
    s = tok.decode(ids)
    m = re.search(r"<\|im_start\|>user\n(.*?)<\|im_end\|>", s, re.S)
    body = m.group(1)
    return body[: body.rfind("\n" + SUFFIX)] if body.endswith(SUFFIX) else body


def plan_prompt(problem, i, prev):
    board = "\n".join(f"[{j + 1}] {p}" for j, p in enumerate(prev)) if prev else "(none yet; you are the first to post)"
    seen = "" if prev is None else f"\nEach solver posts a short plan to a shared board before solving. Plans already on the board:\n{board}\n"
    return (f"{problem}\n\n{TEAM.format(i=i + 1, n=N)}\n{seen}\nPost your plan now: in at most 60 words, name the method you "
            f"will use and its key idea. Do not solve the problem yet.")


def solve_prompt(problem, i, plans, show_board):
    if show_board:
        board = "\n".join(f"[{j + 1}] {p}" for j, p in enumerate(plans))
        return (f"{problem}\n\n{TEAM.format(i=i + 1, n=N)}\nShared board with every solver's plan:\n{board}\n\nYour own plan "
                f"is [{i + 1}]. Now write your full solution. Follow your plan if it is viable; if the same method was claimed "
                f"by several others, consider switching to one the team has not covered. {SUFFIX}")
    return (f"{problem}\n\n{TEAM.format(i=i + 1, n=N)}\nYour plan: {plans[i]}\n\nNow write your full solution, following "
            f"your plan if it is viable. {SUFFIX}")


def main():
    model, prompts_path, eval_set, cond, T, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6]
    assert cond in ("private", "board")
    tok = AutoTokenizer.from_pretrained(model)
    rows = [r for r in json.load(open(prompts_path)) if r["set"] == eval_set]
    probs = [problem_text(tok, r["prompt_ids"]) for r in rows]
    llm = LLM(model=model, dtype="bfloat16", gpu_memory_utilization=0.85, max_model_len=6144, enable_prefix_caching=True,
              max_num_seqs=1024, max_num_batched_tokens=16384, seed=0,
              compilation_config={"level": 0, "cudagraph_mode": "FULL"})
    chat = lambda s: {"prompt_token_ids": tok.apply_chat_template([{"role": "user", "content": s}], add_generation_prompt=True)}
    gen = lambda prompts, sp: [o.outputs[0] for o in llm.generate(prompts, sp, use_tqdm=False)]
    sp_plan = SamplingParams(temperature=1.0, top_p=1.0, top_k=-1, max_tokens=100, seed=1)
    sp_solve = SamplingParams(temperature=1.0, top_p=1.0, top_k=-1, max_tokens=4096, seed=2)

    # plans[p][t] = list of 8 plan strings for problem p, team t
    plans = [[[] for _ in range(T)] for _ in probs]
    for i in range(N):  # sequential posting for 'board'; independent plans for 'private'
        prev = (lambda p, t: plans[p][t]) if cond == "board" else (lambda p, t: None)
        outs = gen([chat(plan_prompt(probs[p], i, prev(p, t))) for p in range(len(probs)) for t in range(T)], sp_plan)
        for k, o in enumerate(outs):
            plans[k // T][k % T].append(o.text.strip() or "(no plan)")
        print(f"plan round {i + 1}/{N} done", flush=True)
    outs = gen([chat(solve_prompt(probs[p], i, plans[p][t], cond == "board")) for p in range(len(probs)) for t in range(T) for i in range(N)], sp_solve)
    res, k = [], 0
    for p, r in enumerate(rows):
        m = T * N
        res.append({"set": r["set"], "idx": r["idx"], "data_source": r["data_source"], "gt": r["gt"], "cond": cond, "teams": T,
                    "problem": probs[p], "plans": [pl for t in range(T) for pl in plans[p][t]],
                    "texts": [o.text for o in outs[k:k + m]], "lens": [len(o.token_ids) for o in outs[k:k + m]]})
        k += m
    pickle.dump(res, open(out + ".tmp", "wb"))
    os.replace(out + ".tmp", out)
    print("saved", out, len(res), "problems x", T, "teams")


if __name__ == "__main__":
    main()
