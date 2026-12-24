"""Team episodes on math problems under the s^3 harness, against OpenAI-compatible vLLM servers -> one JSON line per team.

  python gen_teams.py --urls http://h:p/v1,... --tok MODEL_DIR --prompt m_teacher_v1 --problems data/polaris_sft.jsonl \
      --offset 0 --count 512 --out runs/teacher_v1/teams.jsonl

The harness is async_rl/s3_rollout.py unchanged (the one the RL trainer uses), so a trace generated here is token-for-token
what the policy would see in training: every agent's sequence is kept as token ids with a mask over the tokens it generated.
--prompt picks the system prompt (protocol.py): m_plain (what the trained policy sees), m_guide_<v> with --guided 1 (guided
generation of demonstrations, guided.py; --judge-url decides which claims name the same method) or m_teacher_<v> (prompt only).
--no-comm is the paper's control: no tools, each agent alone. Answers are graded with math_verify after the rollouts.
--teams-per T runs T independent teams per problem (pass@K evaluation, passk.py); --lean 1 keeps the rows small.
Rows are appended as teams finish; rerunning with the same --out skips the problems already done."""
import argparse, asyncio, concurrent.futures, json, multiprocessing as mp, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.dirname(HERE)
for p in (HERE, SYNC, os.path.join(SYNC, "async_rl")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("CLUSTER_PROMPTS", os.path.join(SYNC, "cluster_prompts.py"))


def grade(job):
    from rl_judge import correct
    return [correct(t, job[1]) for t in job[0]]


async def main(a):
    from transformers import AutoTokenizer
    from s3_rollout import S3Rollout
    tok = AutoTokenizer.from_pretrained(a.tok)
    probs = [json.loads(l) for l in open(a.problems)][a.offset:a.offset + a.count]
    done = set()
    if os.path.exists(a.out):
        done = {(json.loads(l)["id"], json.loads(l)["team"]) for l in open(a.out)}
    jobs = [(p, t) for p in probs for t in range(a.teams_per) if (p["id"], t) not in done]
    print(f"{len(jobs)} teams to run ({len(done)} done), prompt {a.prompt}, n={a.n}, allowance {a.allowance}", flush=True)
    urls = [u.strip() for u in a.urls.split(",") if u.strip()]
    kw = dict(gen_tokens=a.allowance, resp_max=a.resp_max, teams_inflight=a.inflight, seed=a.seed, piece=a.piece, maxlen=a.maxlen)
    if a.guided:        # the script forces the protocol's tool calls (guided.py); needs a guide prompt
        from guided import Guided
        ro = Guided(tok, urls, a.model, judge_url=a.judge_url or None, judge_model=a.judge_model, **kw)
    else:
        ro = S3Rollout(tok, urls, a.model, **kw)
    ro.prompt_name, ro.no_comm, ro.opening, ro.stream_pieces = a.prompt, bool(a.no_comm), False, True
    pool = concurrent.futures.ProcessPoolExecutor(8, mp_context=mp.get_context("spawn"))
    loop = asyncio.get_running_loop()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    f = open(a.out, "a"); t0 = time.time(); n_done = 0

    async def one(k, p, t):
        nonlocal n_done
        try:
            res = await ro.run_team(k, p["problem"], a.n, a.seed + 100003 * (k + a.offset * a.teams_per) + 17 * t)
        except Exception as e:
            print(f"team {p['id']} failed: {e!r}"[:300], flush=True); return
        bad = [r["err"] for r in res if r["finish"] == "error"]
        if bad:         # a request failed (server down, timeout): not a result. Leave the team out so that a rerun does it again
            print(f"team {p['id']}/{t} not written, request error: {bad[0]}"[:300], flush=True); return
        sc = await loop.run_in_executor(pool, grade, ([r["text"] for r in res], p["answer"]))
        agents = [{"agent_id": r["agent_id"], "resp_ids": r["ids"][r["prompt_len"]:], "mask": r["mask"][r["prompt_len"]:], "prompt_len": r["prompt_len"], "text": r["text"],
                   "answer": r["answer"], "correct": int(s), "finish": r["finish"], "err": r["err"], "gen_tokens": r["gen_tokens"], "events": r["events"], "transcript": r["transcript"],
                   **{x: r[x] for x in ("n_send", "n_recv", "n_check", "n_push", "n_wait", "n_wake", "n_bad", "rounds")}} for r, s in zip(res, sc)]
        if a.lean:      # evaluation only: keep the text and the counters, drop the token ids and the turn-by-turn transcript
            for x in agents:
                for key in ("resp_ids", "mask", "transcript"):
                    x.pop(key)
        f.write(json.dumps({"id": p["id"], "team": t, "problem": p["problem"], "gt": p["answer"], "prompt": a.prompt, "no_comm": int(bool(a.no_comm)), "n": a.n, "allowance": a.allowance,
                            "guided": a.guided, "piece": a.piece, "resp_max": a.resp_max, "maxlen": a.maxlen, "names": [r["agent_id"] for r in res], "log": res[0]["log"], "agents": agents}, ensure_ascii=False) + "\n")
        f.flush(); n_done += 1
        if n_done % 25 == 0:
            print(f"{n_done}/{len(jobs)} teams, {time.time() - t0:.0f}s", flush=True)

    await asyncio.gather(*(one(k, p, t) for k, (p, t) in enumerate(jobs)))
    print(f"done {n_done} teams in {time.time() - t0:.0f}s {getattr(ro, 'stats', '')}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls", required=True); ap.add_argument("--model", default="policy"); ap.add_argument("--tok", required=True)
    ap.add_argument("--prompt", default="m_plain"); ap.add_argument("--no-comm", type=int, default=0)
    ap.add_argument("--problems", required=True); ap.add_argument("--offset", type=int, default=0); ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--teams-per", type=int, default=1); ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--allowance", type=int, default=6144); ap.add_argument("--resp-max", type=int, default=8192); ap.add_argument("--maxlen", type=int, default=16384)
    ap.add_argument("--piece", type=int, default=128); ap.add_argument("--inflight", type=int, default=16, help="teams in flight per server")
    ap.add_argument("--guided", type=int, default=0); ap.add_argument("--judge-url", default=""); ap.add_argument("--judge-model", default="judge")
    ap.add_argument("--lean", type=int, default=0, help="1: rows without token ids and transcripts (large evaluations; not usable as SFT data)")
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--out", required=True)
    asyncio.run(main(ap.parse_args()))
