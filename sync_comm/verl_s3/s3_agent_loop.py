"""s^3 team rollouts + Poly-EPO reward as a verl (0.9.1) agent loop.

verl hands every agent-loop worker a chunk of the batch in which each prompt appears n times (one sample per team member,
same `uid`).  The first sample of a uid to arrive starts the whole team (S3Rollout.run_agent / final_answer from
async_rl/s3_rollout.py, unchanged harness), the other n-1 samples await the same task and each takes one member's trajectory.
As soon as a team finishes it is graded (math_verify) and clustered by the judge, and every member gets its Poly-EPO
advantage as its reward_score.  The trainer is run with adv_estimator=grpo and norm_adv_by_std_in_grpo=False: the Poly-EPO
advantages already have zero mean within a team, so grpo's mean subtraction leaves them unchanged.
So judging is streamed (overlaps the other teams' rollouts) and the policy update / old-log-prob passes are verl's FSDP ones.

Generation goes through verl's LLMServerClient (vLLM replicas, weights synced by verl); a per-agent request id keeps an
agent's pieces on one replica for prefix caching.  verl runs the n sessions of a prompt in one worker, so a team never
spans workers.

Trainer modes (trainer.v1.trainer_mode): the loop is the same for sync, colocate_async and separate_async.  The async
trainers hand out a FullyAsyncLLMServerClient and abort / pause the servers around weight updates, so there
  - every streamed request first passes verl's admission gate (a 1-token request through the client: it parks while the
    servers are paused, is re-routed when a replica left the rotation, and returns the replica's policy version),
  - an aborted or stalled stream is resumed from the tokens already received (S3Rollout.complete_stream),
  - each agent records the range of policy versions that generated its tokens (min/max_global_steps, used by the replay
    buffer's staleness control); the team record carries ver_min / ver_max / submit_step / resumes.
"""
import asyncio, concurrent.futures, itertools, json, multiprocessing as mp, os, random, sys, time
from typing import Any

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SYNC = os.path.dirname(HERE)
for p in (SYNC, os.path.join(SYNC, "async_rl")):
    if p not in sys.path:
        sys.path.insert(0, p)

from verl.experimental.agent_loop.agent_loop import AgentLoopBase, AgentLoopOutput, AgentLoopMetrics  # noqa: E402

from s3_rollout import S3Rollout, NAME_POOL  # noqa: E402
from gen_s3 import Board  # noqa: E402
from gen_sync import SUFFIX  # noqa: E402

TEAM_N = int(os.environ.get("S3_TEAM_N", "8"))
TEAMS_PER = int(os.environ.get("S3_TEAMS_PER_PROBLEM", "1"))     # training: teams per problem (rollout.n = TEAM_N * TEAMS_PER); eval: 1
# member   = Poly-EPO per-agent advantage inside one team (zero-sum within the team; needs TEAM_N > 4)
# team_loo = every member gets its team's set score minus the mean set score of the OTHER teams on the same problem
OBJECTIVE = os.environ.get("S3_OBJECTIVE", "team_loo" if TEAMS_PER > 1 else "member")
# team_loo score f: "set" = mean correctness x distinct clusters / team size (Poly-EPO set score); "acc" = mean correctness only (baseline);
# "correct_div" = distinct approaches among the correct solutions / team size (a wrong or unfinished solution earns nothing)
# "any_len" | "poly_len" | "div_len" | "acc_len": the s^3 length-discounted scores (normal MARL and the two diversity arms; poly_len and div_len need the judge)
TEAM_SCORE = os.environ.get("S3_TEAM_SCORE", "set")
# Diversity count of poly_len / div_len: "all" = distinct approaches among all solutions except the judge's degenerate cluster 100
# (the Poly-EPO count: a different approach counts even when its answer is wrong); "correct" = among the correct solutions only
# (every run up to Dec 8).
DIV_COUNT = os.environ.get("S3_DIV_COUNT", "all")
# "any"     = 1 if any member's answer is correct, else 0 (simplest MARL team reward)
# "any_len" = s^3 paper (arXiv 2611.08615) reward: any x (1 - LEN_LAMBDA x min(1, team tokens / (TEAM_N x LEN_L))); failures cost nothing
LEN_LAMBDA = float(os.environ.get("S3_LEN_LAMBDA", "0.25"))
# team_grpo objective (s^3 paper): A_k = (f_k - mean f) / (std f + 1e-8) over the TEAMS_PER teams of a problem, same A for every member token
# team_mean objective (Poly-EPO, Dr. GRPO): A_k = f_k - mean f, no division by the std
USE_JUDGE = os.environ.get("S3_JUDGE", "1") == "1"       # 0: no clustering judge (rewards that do not need one); clusters logged as -1
SAVE_ALL_VAL = os.environ.get("S3_SAVE_ALL_VAL", "0") == "1"   # save every eval team's full transcripts (for offline judging later)
ALLOWANCE = int(os.environ.get("S3_ALLOWANCE", "6144"))
RESP_MAX = int(os.environ.get("S3_RESP_MAX", "12288"))
MAXLEN = int(os.environ.get("S3_MAXLEN", "16384"))
FINAL_TOKENS = 1024
LEN_L = int(os.environ.get("S3_LEN_L", str(ALLOWANCE + FINAL_TOKENS)))   # per-agent allowance L in the length penalty (work + final answer)
JUDGE_URL = os.environ.get("JUDGE_URL", "http://127.0.0.1:8100/v1")
LOG_DIR = os.environ.get("S3_LOG_DIR", "/workspace/ckpt/s3verl/teams")
EARLY_FINAL = os.environ.get("S3_EARLY_FINAL", "1") == "1"
STALL_S = float(os.environ.get("S3_STALL_S", "60"))   # async trainers only: a stream with no data for this long is resubmitted
SAMPLES_PER_STEP = int(os.environ.get("S3_SAMPLES_PER_STEP", "2"))   # full team transcripts saved per worker per step

VAL_SOURCES = ("math_500", "polaris_heldout")   # evaluation rows: one team per problem, logged to val_teams.jsonl with their data_source
_TEAMS: dict[str, dict] = {}
_POOL = None
_JUDGE = None
_JSEM = None
_SAVED: dict = {}
_ADDR: dict = {}   # server id -> (httpx client, served model name)
_ADDR_OF: dict = {}  # request id -> server id


def _pool():
    global _POOL
    if _POOL is None:   # math_verify uses SIGALRM, which only works in a process's main thread
        _POOL = concurrent.futures.ProcessPoolExecutor(8, mp_context=mp.get_context("spawn"))
    return _POOL


_JRR = [0]


def _judge():
    """(client, semaphore) for the next judge replica, round-robin over JUDGE_URL (comma-separated)."""
    global _JUDGE, _JSEM
    if _JUDGE is None:
        from openai import AsyncOpenAI
        _JUDGE = [AsyncOpenAI(base_url=u.strip(), api_key=os.environ.get("JUDGE_API_KEY") or "EMPTY", timeout=900) for u in JUDGE_URL.split(",") if u.strip()]
        _JSEM = asyncio.Semaphore(int(os.environ.get("JUDGE_CONCURRENCY", "64")))     # per worker process
    _JRR[0] += 1
    return _JUDGE[(_JRR[0] + os.getpid()) % len(_JUDGE)], _JSEM


def polyepo_adv(scores, clusters, n_set=4):
    """per-response Poly-EPO advantage (mean over the n_set-subsets containing it of set score - mean set score); set score
    = mean correctness x (#distinct non-degenerate clusters) / n_set.  Same as async_rl/rl_train.py and the repro's core_algos."""
    n = len(scores); n_set = min(n_set, n)
    subsets = list(itertools.combinations(range(n), n_set))
    adv = np.zeros(n); cnt = np.zeros(n)
    ss = np.array([np.mean([scores[i] for i in s]) * len({clusters[i] for i in s if clusters[i] != 100}) / n_set for s in subsets])
    base = ss.mean()
    for s, v in zip(subsets, ss):
        for i in s:
            adv[i] += v - base; cnt[i] += 1
    return adv / cnt, float(base)


class VerlS3(S3Rollout):
    """S3Rollout whose completion call goes to verl's LLMServerClient instead of an HTTP vLLM server."""

    def __init__(self, server_manager, tok):
        self.tok, self.sm = tok, server_manager
        self.allowance, self.resp_max, self.piece, self.final_tokens, self.maxlen = ALLOWANCE, RESP_MAX, int(os.environ.get("S3_PIECE", "1024")), FINAL_TOKENS, MAXLEN
        self.rng = random.Random()
        self.eos = tok.convert_tokens_to_ids("<|im_end|>")
        self.eos_ids = {self.eos, tok.convert_tokens_to_ids("<|endoftext|>")}
        self.enc_cache = {}
        self.global_step = -1
        self.lps = {}   # request id (one per agent) -> rollout logprobs of its generated tokens, in order
        self.ver = {}   # request id -> [min, max] policy version (verl global step) that generated its tokens
        self.start_step = None
        # async trainers (colocate_async / separate_async) pause and abort the servers around weight updates
        self.is_async = type(server_manager).__name__ == "FullyAsyncLLMServerClient"
        self.stall_s = STALL_S if self.is_async else 0.0
        self.n_resumed = 0

    def note_version(self, rid, *steps):
        steps = [int(g) for g in steps if g is not None]
        if not steps:
            return
        self.global_step = max(steps)
        if self.start_step is None:
            self.start_step = min(steps)
        v = self.ver.setdefault(rid, [min(steps), max(steps)])
        v[0], v[1] = min(v[0], *steps), max(v[1], *steps)

    async def before_stream(self, rid):
        if self.is_async:
            await self.probe_step(rid)

    async def complete(self, cl, ids, max_tokens, seed, stop):
        sp = {"temperature": 1.0, "top_p": 1.0, "top_k": -1, "max_tokens": int(max_tokens), "seed": int(seed) % (2**31), "logprobs": True}
        if stop:
            sp.update(stop=list(stop), include_stop_str_in_output=True)
        err = None
        for attempt in range(4):
            try:
                out = await self.sm.generate(request_id=cl, prompt_ids=list(ids), sampling_params=dict(sp))
                if out.stop_reason in ("aborted", "abort"):
                    raise RuntimeError("aborted")
                break
            except Exception as e:
                err = e
                await asyncio.sleep(2 + 3 * attempt)
        else:
            raise RuntimeError(f"completion failed: {err!r}")
        ef = out.extra_fields
        self.note_version(cl, ef.get("global_steps"), ef.get("min_global_steps"), ef.get("max_global_steps"))
        tids = list(out.token_ids)
        self.lps.setdefault(cl, []).extend(out.log_probs if out.log_probs is not None else [0.0] * len(tids))
        text = self.tok.decode(tids, skip_special_tokens=True)
        if tids and tids[-1] in self.eos_ids:
            return tids, text, "stop", None
        if stop and any(s in text[-48:] for s in stop):
            return tids, text, "stop", next(s for s in stop if s in text[-48:])
        return tids, text, ("length" if len(tids) >= max_tokens else "stop"), None

    async def stream_target(self, rid):
        """Sticky replica for this agent from verl's load balancer -> its OpenAI-compatible HTTP endpoint."""
        import httpx
        sid, handle = await self.sm._acquire_server(rid)
        if sid not in _ADDR:
            host, port = await handle.get_server_address.remote()
            base = f"http://{host}:{port}"
            cl = httpx.AsyncClient(base_url=base, timeout=httpx.Timeout(3600, connect=60), limits=httpx.Limits(max_connections=2048, max_keepalive_connections=512))
            model = (await cl.get("/v1/models")).json()["data"][0]["id"]
            _ADDR[sid] = (cl, model)
        cl, model = _ADDR[sid]
        _ADDR_OF[rid] = sid
        return cl, "/v1/completions", model, (lambda: self.sm._release_server(sid, request_id=rid))

    def record_logprobs(self, cl, tids, lps):
        self.lps.setdefault(cl, []).extend(lps if len(lps) == len(tids) else [0.0] * len(tids))

    async def probe_step(self, rid):
        """policy version (verl global step) of the replica serving `rid`, via one 1-token generate through verl's client;
        with an async trainer this is also the admission gate (the call returns once the replica accepts work)"""
        out = await self.sm.generate(request_id=rid, prompt_ids=[self.eos], sampling_params={"max_tokens": 1, "temperature": 1.0, "logprobs": False})
        self.note_version(rid, out.extra_fields.get("global_steps"))

    async def spec_counters(self, rid):
        """cumulative (accepted, drafted) MTP tokens of the replica serving `rid` (for acceptance-rate tracking)"""
        import re
        try:
            cl, _, _, release = await self.stream_target(rid)
            release()
            t = (await cl.get("/metrics", timeout=10)).text
            g = lambda k: float(re.search(r"^" + k + r"\{[^}]*\} ([0-9.e+]+)", t, re.M)[1])
            return g("vllm:spec_decode_num_accepted_tokens(?:_total)?"), g("vllm:spec_decode_num_draft_tokens(?:_total)?")
        except Exception:
            return None, None

    async def cluster(self, context, responses):
        from rl_judge import cluster_one
        client, sem = _judge()
        return await cluster_one(client, sem, context, responses, "judge")

    async def team(self, uid, problem, gt, n):
        t0 = time.time()
        names = self.rng.sample(NAME_POOL, n)
        board = Board(names)
        if self.stream_pieces and not self.is_async:      # async: every stream is gated/probed per agent
            await self.probe_step(f"{uid}-probe")
        seed = self.rng.randrange(1 << 30)
        ends = {}

        async def timed_agent(j, me):
            st = await self.run_agent(f"{uid}-{me}", board, names, me, problem, seed + 13 * j)
            ends[me] = time.time() - t0
            if EARLY_FINAL and st["answer"] is None and (st["finish"] in ("spent", "context") or (self.no_comm and st["finish"] == "idle")):
                # an agent out of allowance/context can never act again and the final-answer request does not depend on
                # the team state, so asking now is identical to asking once the team is quiet (idle agents still wait)
                await self.final_answer(f"{uid}-{me}", st, seed + 13 * j)
                st["early_final"] = True
            return st
        res = await asyncio.gather(*(timed_agent(j, me) for j, me in enumerate(names)))
        t_agents = time.time() - t0
        await asyncio.gather(*(self.final_answer(f"{uid}-{names[j]}", st, seed + 13 * j) for j, st in enumerate(res)
                               if st["answer"] is None and st["finish"] != "error" and not st.get("early_final")))
        t_roll = time.time() - t0
        slowest = max(res, key=lambda st: ends[st["agent_id"]])
        timing = {"t_agents": t_agents, "t_final": t_roll - t_agents, "n_final": sum(st.get("final_used") is not None for st in res), "n_early_final": sum(bool(st.get("early_final")) for st in res),
                  "agent_end_p50": sorted(ends.values())[len(ends) // 2], "slowest_used": slowest["used"], "slowest_finish": slowest["finish"],
                  "slowest_waits": slowest["n_wait"], "slowest_pieces": slowest["pieces"], "slowest_seq": len(slowest["seq"]),
                  "t_start_abs": t0, "agent_ends": sorted(round(v, 2) for v in ends.values())}
        spec_acc, spec_draft = await self.spec_counters(f"{uid}-{names[0]}") if self.stream_pieces else (None, None)
        texts = ["\n\n".join(st["segs"]) for st in res]
        from rl_judge import correct
        loop = asyncio.get_running_loop()
        sc_f = [loop.run_in_executor(_pool(), correct, t, gt) for t in texts]
        if USE_JUDGE:
            cl = await self.cluster(problem + "\n" + SUFFIX, texts)
            judge_fail = int(type(cl).__name__ == "JudgeFailed"); cl = list(cl)
        else:
            cl, judge_fail = list(range(n)), 0       # placeholder, not used by the any / any_len rewards
        sc = [int(x) for x in await asyncio.gather(*sc_f)]
        adv, base = polyepo_adv(sc, cl)
        uniq = len({c for c in cl if c != 100}) if USE_JUDGE else -1
        team_tok = sum(st["used"] + st.get("final_used", 0) for st in res)
        len_frac = min(1.0, team_tok / (n * LEN_L))
        any_ok = float(max(sc) if sc else 0)
        fins = [_boxed(t) for t in texts]; fins = [f[-1] for f in fins if f]
        uniq_correct = len({c for c, s_ in zip(cl, sc) if s_ and c != 100})     # distinct approaches among the CORRECT solutions
        d_cnt = max(uniq, 0) if DIV_COUNT == "all" else uniq_correct     # the count the diversity arms are paid for
        t_all = time.time() - t0
        vs = [v for k, v in self.ver.items() if not k.endswith("-probe")] or list(self.ver.values()) or [[self.global_step, self.global_step]]
        ver_min, ver_max = min(v[0] for v in vs), max(v[1] for v in vs)
        # step = policy version the team started on (sync: the only one); ver_min..ver_max = versions that generated its tokens
        adopt = [adopted(st["transcript"], t) for st, t in zip(res, texts)]
        disc = 1 - LEN_LAMBDA * len_frac      # the s^3 length discount, shared by every *_len team score
        # own_score = the active team score before the length discount. The oversampling filter (FILTER_METRIC=own_score) drops a problem
        # when it is identical for all of its teams, i.e. when the length discount would be the only source of advantage.
        own = {"any_len": any_ok, "acc_len": float(np.mean(sc)), "poly_len": float(np.mean(sc)) * d_cnt / n, "div_len": 0.5 * any_ok + 0.5 * d_cnt / n}.get(TEAM_SCORE, any_ok)
        rec = {"any_correct": any_ok, "own_score": round(float(own), 6), "score_any_len": any_ok * disc, "team_tokens": team_tok, "len_frac": len_frac,
               # diversity arms with the same discount and the same count (S3_DIV_COUNT: all approaches, or those of the correct solutions):
               # poly = mean correctness x count / n, div = half any-correct + half count / n, acc = mean correctness
               "score_poly_len": float(np.mean(sc)) * d_cnt / n * disc, "score_div_len": (0.5 * any_ok + 0.5 * d_cnt / n) * disc, "div_count": DIV_COUNT, "score_acc_len": float(np.mean(sc)) * disc,
               "answers_distinct": len(set(fins)), "n_boxed": len(fins), "sim4": pair_sim(texts), "judged": int(USE_JUDGE),
               "judge_fail": judge_fail, "adopt": float(np.mean([a == 1 for a in adopt])), "own_answer": float(np.mean([a == 0 for a in adopt])),
               "boxed_sent": float(np.mean([any("\\boxed" in e.get("text", "") for e in st["events"] if e["type"] == "send") for st in res])), "clusters_correct": uniq_correct, "correct_div": uniq_correct / n, "step": self.start_step if self.start_step is not None else self.global_step, "ver_min": ver_min, "ver_max": ver_max,
               "resumes": self.n_resumed, "mixed_agents": sum(v[0] != v[1] for v in vs), "uid": uid, "acc": float(np.mean(sc)), "clusters": uniq, "set_score": base, "deg100": float(np.mean([c == 100 for c in cl])),
               "sends": float(np.mean([st["n_send"] for st in res])), "recv": float(np.mean([st["n_recv"] for st in res])), "pushes": float(np.mean([st["n_push"] for st in res])),
               "waits": float(np.mean([st["n_wait"] for st in res])), "bad_tool": float(np.mean([st["n_bad"] for st in res])),
               "stop": float(np.mean([st["finish"] == "stop" for st in res])), "err": float(np.mean([st["finish"] == "error" for st in res])),
               "gen_tokens": float(np.mean([st["used"] + st.get("final_used", 0) for st in res])), "resp_tokens": float(np.mean([len(st["seq"]) - st["prompt_len"] for st in res])),
               "t_rollout": t_roll, "t_judge": t_all - t_roll, "t_done": time.time(), "spec_acc": spec_acc, "spec_draft": spec_draft, **timing,
               "replica": (str(_ADDR_OF.get(f"{uid}-{names[0]}")) if _ADDR_OF else None)}
        for st, me in zip(res, names):
            st["lps"] = self.lps.get(f"{uid}-{me}", [])
            st["ver"] = self.ver.get(f"{uid}-{me}", [ver_min, ver_max])
        return {"res": res, "sc": sc, "cl": cl, "adv": adv, "rec": rec, "names": names, "log": board.log, "texts": texts}


def _shingles(t, k=4):
    w = t.split()
    return {" ".join(w[i:i + k]) for i in range(max(0, len(w) - k + 1))}


def pair_sim(texts):
    """Mean pairwise Jaccard similarity of teammates' word 4-gram sets: a judge-free proxy for how much of the work is shared/copied."""
    S = [_shingles(t) for t in texts]
    v = [len(a & b) / len(a | b) for a, b in itertools.combinations(S, 2) if a | b]
    return float(np.mean(v)) if v else 0.0


def _boxed(s):
    """All \\boxed{...} contents in s (balanced braces), whitespace removed."""
    out, i = [], 0
    while True:
        i = s.find("\\boxed{", i)
        if i < 0: return out
        j, d = i + 7, 1
        while j < len(s) and d:
            d += {"{": 1, "}": -1}.get(s[j], 0); j += 1
        out.append("".join(s[i + 7:j - 1].split())); i = j


def adopted(transcript, text):
    """Answer adoption, rule-based: 1 if the agent's final boxed answer first reached it in a teammate's message (a read result) before the
    agent itself wrote that answer (in its own text or messages); 0 if it wrote it first; -1 if it gave no boxed answer.
    Misses answers passed on in words rather than in \\boxed{}."""
    fin = _boxed(text)
    if not fin: return -1
    a, seen = fin[-1], False
    for t in transcript:
        if t["role"] in ("assistant", "tool_call") and a in _boxed(t["content"]): return 1 if seen else 0
        if t["role"] == "tool" and "[agent_" in t["content"] and a in _boxed(t["content"]): seen = True
    return 1 if seen else 0


def _write(kind, rec, team, problem, gt):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(os.path.join(LOG_DIR, f"{kind}_teams.jsonl"), "a") as f:
        f.write(json.dumps({"kind": kind, **rec}) + "\n")
    key = (kind, rec["step"], os.getpid())
    if _SAVED.get(key, 0) < SAMPLES_PER_STEP or (SAVE_ALL_VAL and kind == "val"):
        _SAVED[key] = _SAVED.get(key, 0) + 1
        d = os.path.join(LOG_DIR, "samples"); os.makedirs(d, exist_ok=True)
        agents = [{"agent_id": st["agent_id"], "text": t, "answer": st["answer"], "finish": st["finish"], "correct": s, "cluster": c, "adv": float(a),
                   "events": st["events"], "transcript": st["transcript"], "n_send": st["n_send"], "n_recv": st["n_recv"], "n_push": st["n_push"]}
                  for st, t, s, c, a in zip(team["res"], team["texts"], team["sc"], team["cl"], team["adv"])]
        json.dump({"problem": problem, "gt": gt, **rec, "log": team["log"], "agents": agents},
                  open(os.path.join(d, f"{kind}_step{rec['step']}_{rec['uid'][:8]}{rec['uid'][36:]}.json"), "w"), ensure_ascii=False)


async def _group(tasks):
    """All teams of one problem; with the team_loo objective the reward of every member of team k is
    f_k - mean_{j != k} f_j, f = the team's set score (mean correctness x distinct clusters / team size)."""
    teams = await asyncio.gather(*tasks)
    f = [float(t["rec"][{"acc": "acc", "correct_div": "correct_div", "any": "any_correct", "any_len": "score_any_len", "poly_len": "score_poly_len", "div_len": "score_div_len", "acc_len": "score_acc_len"}.get(TEAM_SCORE, "set_score")]) for t in teams]
    for k, t in enumerate(teams):
        t["rec"].update(team_idx=k, teams_per_problem=len(teams), objective=OBJECTIVE if len(teams) > 1 else "member", team_reward=f[k])
        if OBJECTIVE == "team_loo" and len(teams) > 1:
            base = (sum(f) - f[k]) / (len(teams) - 1)
            t["adv"] = np.full(len(t["sc"]), f[k] - base)
            t["rec"].update(team_adv=f[k] - base, loo_baseline=base, team_score=TEAM_SCORE)
        elif OBJECTIVE == "team_mean" and len(teams) > 1:      # Poly-EPO / Dr. GRPO: score minus the group mean, no division by the std
            a = f[k] - np.mean(f)
            t["adv"] = np.full(len(t["sc"]), a)
            t["rec"].update(team_adv=float(a), loo_baseline=float(np.mean(f)), team_score=TEAM_SCORE)
        elif OBJECTIVE == "team_grpo" and len(teams) > 1:
            a = (f[k] - np.mean(f)) / (np.std(f, ddof=1) + 1e-8)
            t["adv"] = np.full(len(t["sc"]), a)
            t["rec"].update(team_adv=float(a), loo_baseline=float(np.mean(f)), team_score=TEAM_SCORE)
    return teams


class S3TeamAgentLoop(AgentLoopBase):
    async def run(self, sampling_params: dict[str, Any], **kwargs) -> AgentLoopOutput:
        uid = str(kwargs["uid"])
        info = kwargs.get("extra_info") or {}
        problem = info["problem"]
        gt = str((kwargs.get("reward_model") or {}).get("ground_truth", info.get("answer")))
        kind = "val" if kwargs.get("data_source") in VAL_SOURCES else "train"
        ent = _TEAMS.get(uid)
        if ent is None:
            K = 1 if kind == "val" else TEAMS_PER
            tasks = [asyncio.ensure_future(VerlS3(self.server_manager, self.tokenizer).team(f"{uid}-t{i}" if K > 1 else uid, problem, gt, TEAM_N)) for i in range(K)]
            ent = _TEAMS[uid] = {"task": asyncio.ensure_future(_group(tasks)), "next": 0, "done": 0, "K": K}
        k = ent["next"]; ent["next"] += 1
        teams = await ent["task"]
        ent["done"] += 1
        if ent["done"] >= TEAM_N * ent["K"]:
            _TEAMS.pop(uid, None)
        team = teams[(k // TEAM_N) % len(teams)]      # session k -> team k // TEAM_N, member k % TEAM_N
        if k % TEAM_N == 0 and k // TEAM_N < len(teams):
            team["rec"]["problem_uid"] = uid
            team["rec"]["data_source"] = str(kwargs.get("data_source"))
            team["rec"]["submit_step"] = int(kwargs["global_steps"]) if kwargs.get("global_steps") is not None else None
            _write(kind, team["rec"], team, problem, gt)
        st = team["res"][k % TEAM_N]
        rl = self.rollout_config.response_length
        pl = st["prompt_len"]
        resp, mask = st["seq"][pl:][:rl], st["mask"][pl:][:rl]
        it = iter(st["lps"])
        full_lp = [next(it, 0.0) if m else 0.0 for m in st["mask"][pl:]]
        lps = full_lp[:rl]
        if st["finish"] == "error" or sum(mask) == 0:
            mask = [0] * len(resp)   # contributes nothing to the loss
        rec = team["rec"]
        extra = {"acc": float(team["sc"][k % TEAM_N]), "team_acc": rec["acc"], "clusters": float(rec["clusters"]), "set_score": rec["set_score"],
                 "sends": float(st["n_send"]), "recv": float(st["n_recv"]), "pushes": float(st["n_push"]), "stop": float(st["finish"] == "stop"),
                 "gen_tokens": float(st["used"] + st.get("final_used", 0)), "team_adv": float(team["adv"][k % TEAM_N]),
                 "any_correct": rec["any_correct"], "own_score": rec["own_score"], "len_frac": rec["len_frac"], "sim4": rec["sim4"], "answers_distinct": float(rec["answers_distinct"]),
                 "adopt": rec["adopt"], "team_reward": float(rec.get("team_reward", 0.0))}
        return AgentLoopOutput(prompt_ids=st["seq"][:pl], response_ids=resp, response_mask=mask, response_logprobs=lps, reward_score=float(team["adv"][k % TEAM_N]),
                               num_turns=1 + len(st["transcript"]), metrics=AgentLoopMetrics(generate_sequences=rec["t_rollout"], compute_score=rec["t_judge"]),
                               extra_fields={"reward_extra_info": extra, "turn_scores": [], "tool_rewards": [], "min_global_steps": int(st["ver"][0] if st["ver"][0] is not None else 0), "max_global_steps": int(st["ver"][1] if st["ver"][1] is not None else 0)})
