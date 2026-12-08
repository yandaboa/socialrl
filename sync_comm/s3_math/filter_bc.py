"""Filtered behaviour cloning data: keep the histories that follow the protocol, re-render them under the plain prompt.

  python filter_bc.py --tok MODEL_DIR --out runs/r1/sft.jsonl [--judge-url URL] [--max-per-problem 4] teams1.jsonl [teams2.jsonl ...]

A history (one agent of one team) is kept when
  - the agent's final answer is correct (so its team succeeded),
  - it follows the protocol on its own evidence (metrics.py `keep`: claim first, every notification read, a true answer
    report, its own boxed finish, template-only messages, no invalid call, no words from the generation prompt, no unresolved
    duplicate of a lower-numbered teammate's method that it had read, no unprompted switch, and, with a judge, work that
    carries out the claimed method),
  - it fits the response cap.
The filter never looks at how many distinct methods the team ended with, so the SFT start is not selected on the diversity
count that the RL objectives differ on.
Each kept history is written as token ids for SFT: the PLAIN system prompt (protocol.py m_plain, same name, allowance and
tools) followed by the generated response exactly as it was (the tokens after the prompt do not depend on the prompt text),
with a mask over the agent's own tokens."""
import argparse, asyncio, json, os, random, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.dirname(HERE)
for p in (HERE, SYNC, os.path.join(SYNC, "async_rl")):
    if p not in sys.path:
        sys.path.insert(0, p)
from metrics import analyse, summarise  # noqa: E402
from protocol import system_prompt_math  # noqa: E402
from gen_s3 import TOOLS  # noqa: E402
from gen_sync import SUFFIX  # noqa: E402


def plain_prompt_ids(tok, row, me):
    p = tok.apply_chat_template([{"role": "system", "content": system_prompt_math("m_plain", me, row["allowance"], row["maxlen"])},
                                 {"role": "user", "content": f"{row['problem']}\n\n{SUFFIX}"}], tokenize=False, add_generation_prompt=True, enable_thinking=False, tools=TOOLS)
    return tok(p, add_special_tokens=False).input_ids


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("teams", nargs="+"); ap.add_argument("--tok", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--judge-url", default=""); ap.add_argument("--judge-model", default="judge"); ap.add_argument("--max-per-problem", type=int, default=4)
    ap.add_argument("--val", type=int, default=64, help="histories held out for the validation loss"); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.tok)
    rows = [json.loads(l) for f in a.teams for l in open(f)]
    ams, tms = asyncio.run(analyse(rows, a.judge_url or None, a.judge_model))
    why, out, per = Counter(), [], Counter()
    for r, ms in zip(rows, ams):
        for ag, m in zip(r["agents"], ms):
            if not ag["correct"]:
                why["wrong_or_no_answer"] += 1; continue
            if not m["keep"]:
                why["protocol:" + next((k for k, bad in (("claim_first", not m["claim_first"]), ("unread_notification", m["notif_followed"] != m["notif_total"]), ("no_true_report", not m["report_true"]),
                                                         ("not_own_finish", not m["own_finish"]), ("off_template", m["template_share"] != 1.0), ("bad_tool", m["n_bad"] > 0), ("leak", m["leak"]),
                                                         ("unresolved_dup", m["unresolved_dup"]), ("wrong_switch", m["wrong_switch"]), ("claim_not_followed", m.get("follows") is False)) if bad), "other")] += 1
                continue
            if per[r["id"]] >= a.max_per_problem:
                why["per_problem_cap"] += 1; continue
            ids = plain_prompt_ids(tok, r, ag["agent_id"]) + ag["resp_ids"]
            mask = [0] * (len(ids) - len(ag["mask"])) + ag["mask"]
            if len(ag["resp_ids"]) > r["resp_max"]:
                why["too_long"] += 1; continue
            per[r["id"]] += 1; why["kept"] += 1
            out.append({"id": r["id"], "team": r["team"], "agent_id": ag["agent_id"], "src_prompt": r["prompt"], "ids": ids, "mask": mask, "n": len(ids), "n_sup": sum(mask),
                        "n_claims": m["n_claims"], "n_reads": m["n_reads"], "switched": int(m["n_claims"] > 1)})
    random.Random(a.seed).shuffle(out)
    probs = sorted({o["id"] for o in out}); random.Random(a.seed + 1).shuffle(probs)
    vp, val = set(), []
    for pid in probs:                       # validation histories come from whole problems, never split with training
        if len(val) >= a.val:
            break
        vp.add(pid); val += [o for o in out if o["id"] == pid]
    train = [o for o in out if o["id"] not in vp]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    for path, data in ((a.out, train), (a.out.replace(".jsonl", "_val.jsonl"), val)):
        with open(path, "w") as f:
            for o in data:
                f.write(json.dumps(o) + "\n")
    n_ag = sum(len(r["agents"]) for r in rows)
    stats = {"teams": len(rows), "agents": n_ag, "kept": len(out), "train": len(train), "val": len(val), "problems_kept": len(probs), "reasons": dict(why.most_common()),
             "kept_switched": sum(o["switched"] for o in out), "kept_with_reads": sum(o["n_reads"] > 0 for o in out),
             "tokens_p50": sorted(o["n"] for o in out)[len(out) // 2] if out else 0, "sup_tokens_mean": sum(o["n_sup"] for o in out) / max(1, len(out)), "generation": summarise(tms)}
    json.dump(stats, open(a.out.replace(".jsonl", "_stats.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != "generation"}, indent=1))
