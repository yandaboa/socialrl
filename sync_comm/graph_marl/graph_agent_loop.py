"""Maze team rollouts + team-relative GRPO objectives as a verl (0.9.1) agent loop.

verl gives every agent-loop worker a chunk of the batch in which each dataset row (one maze spec) appears n times, all with
the same uid. For training n = TEAM_N x TEAMS_PER: the first call for a uid starts ONE group rollout (TEAMS_PER teams of
TEAM_N agents, all on that maze); every call then returns one agent's trajectory with its advantage as reward_score. The
trainer runs with adv_estimator=grpo and norm_adv_by_std_in_grpo=False: the advantages are already centred within the group,
so grpo's mean subtraction leaves them unchanged. For evaluation n = TEAM_N (one team per maze) and reward_score is the
agent's own success.

Settings (environment variables, set by run_graph.sh):
  GRAPH_OBJECTIVE  ind | team | poly | div          GRAPH_LAMBDA   weight of successful coverage in div (default 0.5)
  GRAPH_STRATEGY   terminal | branch | family       GRAPH_POLY_D   terminal | branch (diversity term of poly)
  GRAPH_TEAM_N, GRAPH_TEAMS_PER, GRAPH_THINK (0/1), GRAPH_COMM (0/1), GRAPH_LOG_DIR, GRAPH_SAMPLES (transcripts saved per worker/step/split)"""
import asyncio
import json
import os
import sys
import time
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verl.experimental.agent_loop.agent_loop import AgentLoopBase, AgentLoopOutput, AgentLoopMetrics  # noqa: E402

from harness import run_team  # noqa: E402
from objectives import group_advantages  # noqa: E402

TEAM_N = int(os.environ.get("GRAPH_TEAM_N", "4"))
TEAMS_PER = int(os.environ.get("GRAPH_TEAMS_PER", "8"))
OBJECTIVE = os.environ.get("GRAPH_OBJECTIVE", "team")
LAM = float(os.environ.get("GRAPH_LAMBDA", "0.5"))
STRATEGY = os.environ.get("GRAPH_STRATEGY", "terminal")
POLY_D = os.environ.get("GRAPH_POLY_D", "terminal")
THINK = os.environ.get("GRAPH_THINK", "0") == "1"
COMM = os.environ.get("GRAPH_COMM", "0") == "1"
LOG_DIR = os.environ.get("GRAPH_LOG_DIR", "/workspace/ckpt/graph/teams")
SAMPLES = int(os.environ.get("GRAPH_SAMPLES", "2"))
LOGPROBS = os.environ.get("GRAPH_LOGPROBS", "1") == "1"
MAX_INFLIGHT = int(os.environ.get("GRAPH_MAX_INFLIGHT", "0"))      # > 0: cap on concurrent generate calls per agent-loop worker
_SEM = None
DROP = ("seq", "mask", "lps", "transcript")

_GROUPS: dict[str, dict] = {}
_SAVED: dict = {}


def _append(path, obj):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)     # one write per line: safe with several workers appending
    try:
        os.write(fd, (json.dumps(obj) + "\n").encode())
    finally:
        os.close(fd)


class GraphTeamAgentLoop(AgentLoopBase):
    def _gen(self, sampling_params):
        temp, top_p = float(sampling_params.get("temperature", 1.0)), float(sampling_params.get("top_p", 1.0))

        async def gen(key, ids, max_tokens):
            sp = {"temperature": temp, "top_p": top_p, "top_k": -1, "max_tokens": int(max_tokens), "logprobs": LOGPROBS, "stop": ["</tool_call>"], "include_stop_str_in_output": True}
            err = None
            global _SEM
            if MAX_INFLIGHT > 0 and _SEM is None:
                _SEM = asyncio.Semaphore(MAX_INFLIGHT)
            for attempt in range(4):
                try:
                    if _SEM is not None:
                        async with _SEM:
                            out = await self.server_manager.generate(request_id=key, prompt_ids=list(ids), sampling_params=dict(sp))
                    else:
                        out = await self.server_manager.generate(request_id=key, prompt_ids=list(ids), sampling_params=dict(sp))
                    if out.stop_reason in ("aborted", "abort"):
                        raise RuntimeError("aborted")
                    return list(out.token_ids), list(out.log_probs) if out.log_probs is not None else []
                except Exception as e:      # noqa: BLE001
                    err = e
                    await asyncio.sleep(2 + 3 * attempt)
            raise RuntimeError(f"generation failed: {err!r}")
        return gen

    async def _group(self, uid, spec, K, kind, split, step, sampling_params):
        t0 = time.time()
        rl = int(self.rollout_config.response_length)
        teams = await asyncio.gather(*(run_team(self.tokenizer, self._gen(sampling_params), spec, N=TEAM_N, key=f"{uid}-t{t}", think=THINK, comm=COMM, resp_cap=rl, strategy=STRATEGY)
                                       for t in range(K)))
        dt = time.time() - t0
        succ = [[a["success"] for a in tm["agents"]] for tm in teams]
        if kind == "train":
            adv, f = group_advantages([tm["team"] for tm in teams], succ, OBJECTIVE, LAM, POLY_D)
        else:
            adv, f = [[float(s) for s in row] for row in succ], [tm["team"]["team_success"] for tm in teams]
        os.makedirs(os.path.join(LOG_DIR, "samples"), exist_ok=True)
        for t, tm in enumerate(teams):
            tm["adv"], tm["dt"] = [float(x) for x in adv[t]], dt
            rec = {"kind": kind, "split": split, "step": step, "uid": uid, "team_idx": t, "seed": spec["seed"], "objective": OBJECTIVE if kind == "train" else None, "score": float(f[t]),
                   "adv": tm["adv"], "t_rollout": dt, "t_done": time.time(), **tm["team"], "agents": [{k: v for k, v in a.items() if k not in DROP} for a in tm["agents"]]}
            _append(os.path.join(LOG_DIR, f"{kind}_teams.jsonl"), rec)
            key = (kind, split, step, os.getpid())
            if _SAVED.get(key, 0) < SAMPLES:
                _SAVED[key] = _SAVED.get(key, 0) + 1
                json.dump({**{k: v for k, v in rec.items() if k != "agents"}, "spec": spec, "messages": tm["messages"],
                           "agents": [{k: v for k, v in a.items() if k not in ("seq", "mask", "lps")} for a in tm["agents"]]},
                          open(os.path.join(LOG_DIR, "samples", f"{kind}_{split}_step{step}_{uid[:8]}_t{t}.json"), "w"), ensure_ascii=False)
        return teams

    async def run(self, sampling_params: dict[str, Any], **kwargs) -> AgentLoopOutput:
        uid = str(kwargs["uid"])
        info = kwargs.get("extra_info") or {}
        split = str(info.get("split", "train"))
        kind = "train" if split == "train" else "val"
        ent = _GROUPS.get(uid)
        if ent is None:
            K = TEAMS_PER if kind == "train" else 1
            step = int(kwargs["global_steps"]) if kwargs.get("global_steps") is not None else -1
            ent = _GROUPS[uid] = {"task": asyncio.ensure_future(self._group(uid, json.loads(info["spec"]), K, kind, split, step, sampling_params)), "next": 0, "done": 0, "K": K}
        k = ent["next"]; ent["next"] += 1
        teams = await ent["task"]
        ent["done"] += 1
        if ent["done"] >= TEAM_N * ent["K"]:
            _GROUPS.pop(uid, None)
        team = teams[(k // TEAM_N) % len(teams)]         # call k -> team k // TEAM_N, member k % TEAM_N
        a = team["agents"][k % TEAM_N]
        rl, pl = int(self.rollout_config.response_length), a["prompt_len"]
        resp, mask = a["seq"][pl:][:rl], a["mask"][pl:][:rl]
        it = iter(a["lps"])
        lps = [next(it, 0.0) if m else 0.0 for m in a["mask"][pl:]][:rl]
        if sum(mask) == 0:
            resp, mask, lps = resp or [self.tokenizer.eos_token_id], [0] * max(1, len(resp)), [0.0] * max(1, len(resp))
        tm = team["team"]
        extra = {"success": float(a["success"]), "team_success": tm["team_success"], "coverage": tm["coverage"], "uniq_terminals": float(tm["uniq_terminals"]), "uniq_branches": float(tm["uniq_branches"]),
                 "reached_terminal": float(a["reached_terminal"]), "gen_tokens": float(a["gen_tokens"]), "turns": float(a["turns"]), "invalid": float(a["invalid"]), "adv": float(team["adv"][k % TEAM_N])}
        return AgentLoopOutput(prompt_ids=a["seq"][:pl], response_ids=resp, response_mask=mask, response_logprobs=lps, reward_score=float(team["adv"][k % TEAM_N]),
                               num_turns=len(a["transcript"]), metrics=AgentLoopMetrics(generate_sequences=team["dt"], compute_score=0.0),
                               extra_fields={"reward_extra_info": extra, "turn_scores": [], "tool_rewards": [], "min_global_steps": max(0, int(kwargs.get("global_steps") or 0)), "max_global_steps": max(0, int(kwargs.get("global_steps") or 0))})
