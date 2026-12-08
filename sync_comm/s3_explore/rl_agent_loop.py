"""RL on the exploration task as a verl (0.9.1) agent loop: team rollouts with the s3_explore harness (episode.run_model, the
same code the evaluation uses) and team-relative GRPO advantages (rl_objectives.py).

verl gives every worker a chunk of the batch in which each dataset row (one tree spec) appears n times with the same uid.
Training: n = TEAM_N x TEAMS_PER; the first call for a uid starts one group rollout (TEAMS_PER teams on that tree, every
explorer finishes) and every call returns one explorer's history with its team's advantage as reward_score. The trainer runs
adv_estimator=grpo with norm_adv_by_std_in_grpo=False, so the advantages pass through unchanged.
Evaluation rows: n = TEAM_N, one team per tree, the episode stops at the first exit, reward_score = team success.

Settings (environment, set by run_s3x.sh): S3X_OBJECTIVE team|mean|poly|div, S3X_LAMBDA, S3X_TOKEN_COST, S3X_STRATEGY terminal|family, S3X_DIVERSITY legacy|leaves|strategies,
S3X_ALLOWANCE (generated tokens per explorer), S3X_TEAM_N, S3X_TEAMS_PER, S3X_LOG_DIR, S3X_SAMPLES."""
import asyncio
import json
import os
import sys
import time
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verl.experimental.agent_loop.agent_loop import AgentLoopBase, AgentLoopMetrics, AgentLoopOutput  # noqa: E402

from episode import run_model  # noqa: E402
from metrics import episode_metrics  # noqa: E402
from rl_objectives import group_advantages, team_score, team_stats  # noqa: E402
from tree_env import tree_from_spec  # noqa: E402

TEAM_N = int(os.environ.get("S3X_TEAM_N", "4")); TEAMS_PER = int(os.environ.get("S3X_TEAMS_PER", "8"))
OBJECTIVE = os.environ.get("S3X_OBJECTIVE", "team"); LAM = float(os.environ.get("S3X_LAMBDA", "0.5")); COST = float(os.environ.get("S3X_TOKEN_COST", "0.25"))
STRATEGY = os.environ.get("S3X_STRATEGY", "terminal"); DIVERSITY = os.environ.get("S3X_DIVERSITY", "legacy"); ALLOWANCE = int(os.environ.get("S3X_ALLOWANCE", "2500"))
LOG_DIR = os.environ.get("S3X_LOG_DIR", "/workspace/ckpt/s3x/teams"); SAMPLES = int(os.environ.get("S3X_SAMPLES", "2"))
KEEP = ("success", "tokens_team", "moves_team", "invalid_rate", "unique_rooms", "room_overlap", "unique_leaves", "leaf_overlap", "first_unique", "first_doors", "messages", "claims", "reports",
        "n_read_messages", "read_share", "template_share", "dup_claim_rate_n", "informed_entries", "entries", "avoided", "false_reports", "agents_out_of_budget", "exit_door_covered", "n_submit", "termination")
_GROUPS: dict = {}
_SAVED: dict = {}


def _append(path, obj):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, (json.dumps(obj) + "\n").encode())
    finally:
        os.close(fd)


class S3xTeamAgentLoop(AgentLoopBase):
    def _gen(self, sampling_params, key):
        temp, top_p = float(sampling_params.get("temperature", 1.0)), float(sampling_params.get("top_p", 1.0))
        tool_end, im_end = self.tokenizer.convert_tokens_to_ids("</tool_call>"), self.tokenizer.convert_tokens_to_ids("<|im_end|>")
        cnt = [0]

        async def gen(ids, max_tokens, seed):
            sp = {"temperature": temp, "top_p": top_p, "top_k": -1, "max_tokens": int(max_tokens), "logprobs": True, "stop": ["</tool_call>"], "include_stop_str_in_output": True}
            cnt[0] += 1; err = None
            for attempt in range(4):
                try:
                    out = await self.server_manager.generate(request_id=f"{key}-{cnt[0]}-{attempt}", prompt_ids=list(ids), sampling_params=dict(sp))
                    if out.stop_reason in ("aborted", "abort"):
                        raise RuntimeError("aborted")
                    t = list(out.token_ids)
                    lps = list(out.log_probs) if out.log_probs is not None else [0.0] * len(t)
                    stop = "tool" if t and t[-1] == tool_end else ("eos" if (t and t[-1] == im_end) or len(t) < int(max_tokens) else "length")
                    return t, stop, lps
                except Exception as e:      # noqa: BLE001
                    err = e
                    await asyncio.sleep(2 + 3 * attempt)
            raise RuntimeError(f"generation failed: {err!r}")
        return gen

    async def _group(self, uid, spec, K, kind, split, step, sampling_params):
        t0 = time.time()
        tree = tree_from_spec(spec)
        rl = int(self.rollout_config.response_length)
        recs = await asyncio.gather(*(run_model(self.tokenizer, self._gen(sampling_params, f"{uid}-t{t}"), tree, f"{kind}/{step}/{uid}/{t}", n_agents=TEAM_N, comm=True, allowance=ALLOWANCE,
                                                keep_ids=True, finish_all=(kind == "train"), resp_cap=rl) for t in range(K)))
        dt = time.time() - t0
        stats = [team_stats(r, tree, ALLOWANCE, STRATEGY) for r in recs]
        if kind == "train":
            scores = [team_score(s, OBJECTIVE, LAM, COST, DIVERSITY) for s in stats]
            adv = group_advantages(scores)
        else:
            scores = [float(r["success"]) for r in recs]; adv = scores
        os.makedirs(os.path.join(LOG_DIR, "samples"), exist_ok=True)
        for t, (r, s) in enumerate(zip(recs, stats)):
            r["adv"], r["dt"] = float(adv[t]), dt
            m = episode_metrics(r, tree, ALLOWANCE)
            row = {"kind": kind, "split": split, "step": step, "uid": uid, "team_idx": t, "tree_seed": tree.seed, "objective": OBJECTIVE if kind == "train" else None, "score": float(scores[t]),
                   "adv": float(adv[t]), "t_rollout": dt, "t_done": time.time(), **{k: v for k, v in s.items() if k != "R"}, "agents_exited": sum(s["R"]), "distinct_exits": len(set(r["exited"].values())),
                   "families": [tree.family_of(r["exited"][n]) if n in r["exited"] else None for n in r["names"]] if tree.family else None,
                   "first_family": [tree.family.get(tree.doors[tree.start][d]) if d >= 0 else None for d in m["first_doors"]] if tree.family else None,
                   **{k: m[k] for k in KEEP if k in m}, "agent_tokens": [r["agents"][n]["gen_tokens"] for n in r["names"]], "agent_states": [r["agents"][n]["state"] for n in r["names"]]}
            _append(os.path.join(LOG_DIR, f"{kind}_teams.jsonl"), row)
            key = (kind, split, step, os.getpid())
            if _SAVED.get(key, 0) < SAMPLES:
                _SAVED[key] = _SAVED.get(key, 0) + 1
                json.dump({**row, "spec": spec, "names": r["names"], "private": r["private"], "log": r["log"], "mail": r["mail"]}, open(os.path.join(LOG_DIR, "samples", f"{kind}_{split}_step{step}_{uid[:8]}_t{t}.json"), "w"))
        return recs

    async def run(self, sampling_params: dict[str, Any], **kwargs) -> AgentLoopOutput:
        uid = str(kwargs["uid"])
        info = kwargs.get("extra_info") or {}
        split = str(info.get("split", "train")); kind = "train" if split == "train" else "val"
        ent = _GROUPS.get(uid)
        if ent is None:
            K = TEAMS_PER if kind == "train" else 1
            step = int(kwargs["global_steps"]) if kwargs.get("global_steps") is not None else -1
            ent = _GROUPS[uid] = {"task": asyncio.ensure_future(self._group(uid, json.loads(info["spec"]), K, kind, split, step, sampling_params)), "next": 0, "done": 0, "K": K}
        k = ent["next"]; ent["next"] += 1
        recs = await ent["task"]
        ent["done"] += 1
        if ent["done"] >= TEAM_N * ent["K"]:
            _GROUPS.pop(uid, None)
        rec = recs[(k // TEAM_N) % len(recs)]
        n = rec["names"][k % TEAM_N]
        rl, pl = int(self.rollout_config.response_length), rec["prompt_len"][n]
        ids, mask, lps = rec["ids"][n], rec["mask"][n], rec["lps"][n]
        resp, rmask, rlps = ids[pl:][:rl], mask[pl:][:rl], lps[pl:][:rl]
        if sum(rmask) == 0:
            resp = resp or [self.tokenizer.eos_token_id]; rmask, rlps = [0] * len(resp), [0.0] * len(resp)
        a = rec["agents"][n]
        extra = {"exited": float(n in rec["exited"]), "team_success": float(rec["success"]), "gen_tokens": float(a["gen_tokens"]), "moves": float(a["moves"]), "invalid": float(a["invalid"]), "adv": float(rec["adv"])}
        gs = max(0, int(kwargs.get("global_steps") or 0))
        return AgentLoopOutput(prompt_ids=ids[:pl], response_ids=resp, response_mask=rmask, response_logprobs=rlps, reward_score=float(rec["adv"]), num_turns=len(rec["private"][n]),
                               metrics=AgentLoopMetrics(generate_sequences=rec["dt"], compute_score=0.0),
                               extra_fields={"reward_extra_info": extra, "turn_scores": [], "tool_rewards": [], "min_global_steps": gs, "max_global_steps": gs})
