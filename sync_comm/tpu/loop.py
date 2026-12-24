"""s^3 team RL without verl: the training loop for TPU hosts (and for any set of OpenAI-compatible vLLM servers plus trainer.py).

On a TPU a chip can be opened by one process only, so verl's layout (trainer, rollout engine and judge sharing every GPU) does not
exist there. This loop keeps the pieces apart:

  policy servers   vllm-torchtpu, one per chip (serve.sh with RELOAD=1)        --policy-urls
  judge server     the approach judge, one chip (serve.sh)                     --judge-url     (arms that need it)
  trainer.py       one process per training chip under torchrun; gets a batch file per step, writes the new weights
  loop.py          this file: rollouts over HTTP, scores, advantages, batch hand-off, weight reload, evaluation, logs

The rollout harness, the team scores and the advantages are the code of the GPU runs, imported unchanged: S3Rollout
(async_rl/s3_rollout.py) and VerlS3.team / _group / _write (verl_s3/s3_agent_loop.py); only the completion calls are replaced by
plain HTTP. The arms and settings are those of s3_math/ops/rl_start.sh (ARM, OBJECTIVE, DIV_COUNT, PROMPTS, MINI, OVERSAMPLE,
FILTER_METRIC) and the oversampling rule is that of verl_s3/oversample_sampler.py. Logs have the same files and fields
(teams/train_teams.jsonl, val_teams.jsonl, oversample.jsonl, samples/), plus steps.jsonl with one line per step.

--schedule sync   rollout -> update -> reload -> next rollout. Same data flow as the GPU runs; the training chips idle during
                  rollouts and the server chips during updates.
--schedule lag1   the rollout of step s+1 runs while the trainer updates on step s, and the servers reload at the next rollout
                  boundary. Every rollout still comes from a single policy version, but that version is one update behind the
                  weights it is trained on. The batch carries the version that generated it and trainer.py computes the old
                  log-probs with those weights (it keeps the weights from before its last update), so the PPO ratio and its clip
                  are taken against the sampling policy, as in sync. A step costs max(rollout, update) instead of the sum.

Problems of step s are fixed by (--seed, s), so a restarted run (--start-step N with trainer.py --resume) draws the same ones.
"""
import argparse, asyncio, itertools, json, math, os, random, sys, time, types, uuid

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.dirname(HERE)
ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True, help="run directory (teams/, io/, steps.jsonl)")
ap.add_argument("--tok", required=True, help="tokenizer / model directory")
ap.add_argument("--policy-urls", required=True, help="comma-separated .../v1 of the policy servers"); ap.add_argument("--model-name", default="policy")
ap.add_argument("--judge-url", default="", help="comma-separated .../v1 of the judge servers (served model name: judge)")
ap.add_argument("--weights", required=True, help="directory trainer.py writes the bfloat16 weights to (the servers read it)")
ap.add_argument("--remote-weights", default="", help="gs:// prefix: the weights are also uploaded there after every update, and policy servers that are not on this machine "
                "(URL host other than 127.0.0.1 / localhost) load them from it (two-machine layouts, e.g. 16 chips as two v6e-8)")
ap.add_argument("--data", default=os.path.join(SYNC, "s3_math/data/rl/train.parquet")); ap.add_argument("--val", default=os.path.join(SYNC, "s3_math/data/rl/val.parquet"))
ap.add_argument("--arm", default="any_len", choices=["any_len", "acc_len", "poly_len", "div_len", "solo_len"])
ap.add_argument("--objective", default="team_mean", choices=["team_mean", "team_grpo", "team_loo"]); ap.add_argument("--div-count", default="all", choices=["all", "correct"])
ap.add_argument("--judge", type=int, default=-1, help="1: run the judge also in an arm that does not need it; default: only poly_len / div_len")
ap.add_argument("--steps", type=int, default=200); ap.add_argument("--start-step", type=int, default=0, help="last finished step (resume)")
ap.add_argument("--prompts", type=int, default=8, help="problems trained on per step"); ap.add_argument("--mini", type=int, default=4, help="problems per gradient step")
ap.add_argument("--oversample", type=int, default=0, help="problems rolled out per step (0: --prompts, no filter)"); ap.add_argument("--filter-metric", default="own_score")
ap.add_argument("--team-n", type=int, default=4); ap.add_argument("--teams-per", type=int, default=8)
ap.add_argument("--allowance", type=int, default=6144); ap.add_argument("--resp-cap", type=int, default=8192); ap.add_argument("--piece", type=int, default=128)
ap.add_argument("--seed", type=int, default=1); ap.add_argument("--schedule", default="sync", choices=["sync", "lag1"])
ap.add_argument("--inflight", type=int, default=24, help="teams in flight per policy server")
ap.add_argument("--resume-every", type=int, default=0, help="also write (and --after-save) the resume state every this many steps, between the --save-every checkpoints")
ap.add_argument("--save-every", type=int, default=10); ap.add_argument("--val-every", type=int, default=10); ap.add_argument("--val-count", type=int, default=100)
ap.add_argument("--val-before", type=int, default=1); ap.add_argument("--update-timeout", type=float, default=7200)
ap.add_argument("--after-save", default="", help="shell command run after every saved checkpoint, e.g. a sync of the run to a bucket (Spot VMs)")
a = ap.parse_args()

# ---- the harness reads its settings from the environment at import time: set them first (same names as verl_s3/run_verl_s3.sh)
solo = a.arm == "solo_len"
team_n, teams_per = (1, a.team_n * a.teams_per) if solo else (a.team_n, a.teams_per)      # solo: 32 independent samples per problem
use_judge = (a.arm in ("poly_len", "div_len")) if a.judge < 0 else bool(a.judge)
if use_judge and not a.judge_url:
    sys.exit("this arm needs --judge-url")
os.environ.update({"S3_TEAM_N": str(team_n), "S3_TEAMS_PER_PROBLEM": str(teams_per), "S3_OBJECTIVE": a.objective, "S3_TEAM_SCORE": "any_len" if solo else a.arm,
                   "S3_DIV_COUNT": a.div_count, "S3_JUDGE": str(int(use_judge)), "S3_JUDGE_STRICT": "2", "S3_LEN_LAMBDA": "0.25", "S3_PROMPT": "m_plain", "S3_OPENING": "0",
                   "S3_PIECE": str(a.piece), "S3_RESP_MAX": str(a.resp_cap), "S3_ALLOWANCE": str(a.allowance), "S3_NO_COMM": str(int(solo)), "S3_STREAM": "1",
                   "S3_LOG_DIR": os.path.join(a.run, "teams"), "S3_SAVE_ALL_VAL": "1", "JUDGE_URL": a.judge_url})
os.environ.setdefault("CLUSTER_PROMPTS", os.path.join(SYNC, "cluster_prompts.py"))        # the judge rubric (rl_judge.py loads it by path)
for p in (SYNC, os.path.join(SYNC, "async_rl"), os.path.join(SYNC, "verl_s3")):
    if p not in sys.path:
        sys.path.insert(0, p)
try:
    import verl.experimental.agent_loop.agent_loop  # noqa: F401
except Exception:          # no verl on this machine: s3_agent_loop only needs three names from it, for the class this loop does not use
    for name in ("verl", "verl.experimental", "verl.experimental.agent_loop", "verl.experimental.agent_loop.agent_loop"):
        sys.modules[name] = types.ModuleType(name)
    m = sys.modules["verl.experimental.agent_loop.agent_loop"]; m.AgentLoopBase, m.AgentLoopOutput, m.AgentLoopMetrics = object, dict, dict
import httpx, numpy as np, pandas as pd, torch  # noqa: E402
import s3_agent_loop as S  # noqa: E402
from s3_rollout import S3Rollout  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402

IO = os.path.join(a.run, "io"); os.makedirs(IO, exist_ok=True); os.makedirs(os.path.join(a.run, "teams"), exist_ok=True)
MAIN = __name__ == "__main__"          # the grading worker processes re-import this file: they need the paths above, not the data
tok = AutoTokenizer.from_pretrained(a.tok) if MAIN else None
URLS = [u.strip().rstrip("/") for u in a.policy_urls.split(",") if u.strip()]


def say(*x):
    print(time.strftime("%H:%M:%S"), *x, flush=True)


def jlog(name, rec):
    with open(os.path.join(a.run, name), "a") as f:
        f.write(json.dumps(rec) + "\n")


class HttpS3(S.VerlS3):
    """VerlS3 (team rollout + scores) whose completions go to one vLLM server over HTTP; every agent of a team uses that server."""

    def __init__(self, client, version):
        super().__init__(None, tok)
        self.client, self.model, self.version = client, a.model_name, version
        self.global_step = self.start_step = version

    async def probe_step(self, rid):
        self.note_version(rid, self.version)

    async def before_stream(self, rid):
        return

    async def stream_target(self, rid):
        return self.client, "/completions", self.model, None

    async def complete(self, rid, ids, max_tokens, seed, stop):
        self.note_version(rid, self.version)
        return await S3Rollout.complete(self, self.client, list(ids), int(max_tokens), int(seed) % (2 ** 31), list(stop) if stop else [])

    async def spec_counters(self, rid):
        return None, None


class Pool:
    def __init__(self):
        lim = httpx.Limits(max_connections=2048, max_keepalive_connections=512)
        self.clients = [httpx.AsyncClient(base_url=u, timeout=httpx.Timeout(3600, connect=60), limits=lim) for u in URLS]
        self.sems = [asyncio.Semaphore(a.inflight) for _ in URLS]
        self.rr = itertools.count()
        self.version = a.start_step          # number of updates in the weights the servers hold

    async def team(self, uid, problem, gt):
        i = next(self.rr) % len(self.clients)
        async with self.sems[i]:
            return await HttpS3(self.clients[i], self.version).team(uid, problem, gt, team_n)

    async def group(self, uid, row, kind, step):
        K = 1 if kind == "val" else teams_per
        tasks = [asyncio.ensure_future(self.team(f"{uid}-t{i}" if K > 1 else uid, row["problem"], row["gt"])) for i in range(K)]
        try:
            teams = await S._group(tasks)
        except Exception as e:
            for t in tasks:
                t.cancel()
            import traceback
            return {"uid": uid, "row": row, "error": repr(e)[:300] + " | " + " <- ".join(l.strip() for l in traceback.format_exc().splitlines()[-9:-1] if l.strip().startswith("File"))[-700:]}
        for t in teams:
            t["rec"].update(problem_uid=uid, data_source=row["src"], submit_step=step)
            S._write(kind, t["rec"], t, row["problem"], row["gt"])
        return {"uid": uid, "row": row, "teams": teams}

    async def reload(self, weights_dir, step):
        """every policy server loads the weights the trainer wrote for `step`"""
        t0 = time.time(); meta = json.load(open(os.path.join(weights_dir, "STEP.json")))
        assert meta["step"] == step, (meta, step)
        remote = [cl for cl in self.clients if cl.base_url.host not in ("127.0.0.1", "localhost")]
        gs = f"{a.remote_weights.rstrip('/')}/v{step}"
        if remote:
            assert a.remote_weights, "policy servers on another machine need --remote-weights"
            p = await asyncio.create_subprocess_exec("gcloud", "storage", "cp", "-r", weights_dir.rstrip("/") + "/*", gs + "/", stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            assert await p.wait() == 0, f"upload of the weights to {gs} failed"

        async def one(cl):
            base = str(cl.base_url).rstrip("/").removesuffix("/v1")
            async def post(path, **kw):      # the server may close an idle connection just as it is reused (ended a run at step 368, Dec 24); both calls can be repeated
                for k in range(4):
                    try:
                        return await cl.post(base + path, **kw)
                    except (httpx.ReadError, httpx.WriteError, httpx.RemoteProtocolError, httpx.ConnectError) as e:
                        if k == 3:
                            raise
                        say(f"{base}{path}: {e!r}, trying again"); await asyncio.sleep(1 + k)
            r = await post("/collective_rpc", json={"method": "load_weights_from", "args": [gs if cl in remote else weights_dir]}, timeout=1800); r.raise_for_status()
            await post("/reset_prefix_cache", timeout=300)
            return r.text[:120]
        uniq = list({str(c.base_url): c for c in self.clients}.values())      # a server listed several times (a larger share of the teams) loads once
        out = await asyncio.gather(*(one(c) for c in uniq))
        self.version = step
        if remote and getattr(self, "last_gs", None):       # the previous upload is no longer needed
            await (await asyncio.create_subprocess_exec("gcloud", "storage", "rm", "-r", self.last_gs, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)).wait()
        self.last_gs = gs if remote else None
        return time.time() - t0, out[0]


def load_rows(path, n=None):
    d = pd.read_parquet(path)
    rows = [{"problem": r.extra_info["problem"], "gt": str((r.reward_model or {}).get("ground_truth", r.extra_info.get("answer"))), "src": str(r.data_source)} for r in d.itertuples()]
    return rows[:n] if n else rows


TRAIN = load_rows(a.data) if MAIN else []; VAL = load_rows(a.val, a.val_count) if MAIN and (a.val_every or a.val_before) else []
N0 = a.oversample or a.prompts
ORDER = list(range(len(TRAIN))); random.Random(a.seed).shuffle(ORDER)


def step_rows(step, wave=0, n=N0):
    """the problems of a step: a fixed slice of the seeded order; later waves of the same step draw from a per-step generator"""
    if wave == 0:
        s = ((step - 1) * N0) % max(1, len(ORDER) - N0 + 1)
        return [TRAIN[i] for i in ORDER[s:s + N0]]
    rng = random.Random(f"{a.seed}-{step}-{wave}")
    return [TRAIN[rng.randrange(len(TRAIN))] for _ in range(n)]


def new_uid(rng):
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


async def rollout(pool, step):
    """-> (groups trained on, statistics). Oversampling: roll out N0 problems, drop those whose filter metric is the same for all
    teams, train on the first --prompts of the rest; a second wave of 2 per missing problem if too few are left."""
    t0 = time.time(); rng = random.Random(f"uid-{a.seed}-{step}"); ver = pool.version
    done, wave, rolled, failed, dropped, kept = [], 0, 0, [], {}, []
    rows = step_rows(step)
    while True:
        res = await asyncio.gather(*(pool.group(new_uid(rng), r, "train", step) for r in rows)); rolled += len(rows)
        for g in res:
            if "error" in g:
                failed.append(g["uid"]); say(f"step {step}: a problem's rollout failed: {g['error']}"); continue
            vals = [float(t["rec"][a.filter_metric]) for t in g["teams"]]
            if a.oversample and max(vals) - min(vals) < 1e-12:
                dropped[g["uid"]] = vals[0]
            else:
                kept.append(g)
        if len(kept) >= a.prompts or not a.oversample or wave >= 3:
            break
        wave += 1; rows = step_rows(step, wave, 2 * (a.prompts - len(kept)))
    sel, surplus = kept[:a.prompts], [g["uid"] for g in kept[a.prompts:]]
    if a.oversample:
        v = list(dropped.values())
        jlog("teams/oversample.jsonl", {"step": step, "metric": a.filter_metric, "rolled": rolled, "waves": wave + 1, "kept": [g["uid"] for g in sel], "dropped_low": sum(x <= 0 for x in v),
                                        "dropped_high": sum(x > 0 for x in v), "dropped": dropped, "surplus": surplus, "failed": failed, "wait_s": round(time.time() - t0, 1)})
    recs = [t["rec"] for g in sel for t in g["teams"]]
    mean = lambda k: round(float(np.mean([r[k] for r in recs])), 4) if recs else None
    st = {"t_rollout": round(time.time() - t0, 1), "policy_version": ver, "rolled": rolled, "kept": len(sel), "dropped": len(dropped), "failed": len(failed), "waves": wave + 1,
          "any_correct": mean("any_correct"), "acc": mean("acc"), "own_score": mean("own_score"), "team_reward": mean("team_reward"), "clusters": mean("clusters"),
          "team_tokens": mean("team_tokens"), "len_frac": mean("len_frac"), "t_team_rollout": mean("t_rollout"), "t_team_judge": mean("t_judge"), "judge_fail": mean("judge_fail"), "err": mean("err")}
    return sel, st


def make_batch(groups, step, version):
    """items for trainer.py: prompt + response tokens, loss mask on the generated tokens, the team's advantage; the mini-batch
    (gradient step) of every sequence is drawn at random, --mini problems' worth of sequences per gradient step"""
    items = []
    for g in groups:
        for t in g["teams"]:
            for j, st in enumerate(t["res"]):
                pl = st["prompt_len"]; resp, mask = st["seq"][pl:][:a.resp_cap], st["mask"][pl:][:a.resp_cap]
                if st["finish"] == "error" or sum(mask) == 0:
                    mask = [0] * len(resp)                       # contributes nothing to the loss (still counts as a sequence, as in verl)
                if pl + len(resp) < 2:
                    continue
                items.append({"ids": list(st["seq"][:pl]) + list(resp), "mask": [0] * pl + [int(x) for x in mask], "adv": float(t["adv"][j])})
    n_mini = max(1, math.ceil(len(items) / (a.mini * team_n * teams_per)))
    order = list(range(len(items))); random.Random(f"mini-{a.seed}-{step}").shuffle(order)
    for pos, i in enumerate(order):
        items[i]["mini"] = pos * n_mini // len(items)
    return {"items": items, "n_mini": n_mini, "save": bool(a.save_every and step % a.save_every == 0) or step == a.steps,
            "resume": bool(a.resume_every and step % a.resume_every == 0), "step": step, "version": version}


AFTER = {}


async def update(batch, step):
    """hand the batch to trainer.py and wait for its answer"""
    t0 = time.time(); f = os.path.join(IO, f"batch_{step}.pt")
    torch.save(batch, f + ".tmp"); os.rename(f + ".tmp", f)
    d = os.path.join(IO, f"done_{step}.json")
    while not os.path.exists(d):
        if time.time() - t0 > a.update_timeout:
            raise RuntimeError(f"trainer did not answer step {step} within {a.update_timeout:.0f} s")
        await asyncio.sleep(0.5)
    st = json.load(open(d)); os.remove(f)
    st["t_update_wall"] = round(time.time() - t0, 1)
    if (batch["save"] or batch["resume"]) and a.after_save:          # in the background: a sync of a checkpoint to a bucket must not hold up the next step
        if AFTER.get("p") is not None and AFTER["p"].returncode is None:
            say(f"step {step}: the previous --after-save command is still running, not started again")
        else:
            AFTER["p"] = await asyncio.create_subprocess_shell(a.after_save, env={**os.environ, "STEP": str(step), "RUN": a.run})
    return st


async def validate(pool, step):
    t0 = time.time(); rng = random.Random(f"val-{a.seed}-{step}"); ver = pool.version
    res = await asyncio.gather(*(pool.group(new_uid(rng), r, "val", step) for r in VAL))
    recs = [g["teams"][0]["rec"] for g in res if "teams" in g]
    by = {}
    for r in recs:
        by.setdefault(r["data_source"], []).append(r)
    out = {"kind": "val", "step": step, "policy_version": ver, "n": len(recs), "failed": len(res) - len(recs), "t_val": round(time.time() - t0, 1),
           **{f"{src}/{k}": round(float(np.mean([r[k] for r in rs])), 4) for src, rs in by.items() for k in ("any_correct", "acc", "clusters", "team_tokens")}}
    jlog("steps.jsonl", out); say("val", json.dumps(out))


async def main():
    pool = Pool()
    for cl in pool.clients:      # fail early when a server is missing
        r = await cl.get("/models"); assert a.model_name in r.text, f"{cl.base_url}: no model {a.model_name}"
    ready = os.path.join(IO, "trainer_ready.json")
    while not os.path.exists(ready):
        say("waiting for trainer.py"); await asyncio.sleep(5)
    t_rel, _ = await pool.reload(a.weights, a.start_step)        # the servers hold exactly the trainer's weights from the first rollout on
    say(f"{a.arm} / {a.objective}: {len(URLS)} policy servers, {json.load(open(ready))['world']} training processes, schedule {a.schedule}, steps {a.start_step + 1}..{a.steps}, "
        f"{N0} problems x {teams_per} teams x {team_n} per step, trained on {a.prompts}; first weight load {t_rel:.1f} s")
    val_task = asyncio.ensure_future(validate(pool, a.start_step)) if (a.val_before and VAL and a.start_step == 0) else None
    pending = None         # lag1: (step, update task, rollout statistics) of the update in flight

    async def finish(p):
        """wait for an update, load its weights into the servers, evaluate when due, log the step"""
        nonlocal val_task
        pstep, task, rst, t_start = p
        ust = await task
        if val_task:
            await val_task; val_task = None                      # an evaluation must not straddle a weight change
        t_rel, _ = await pool.reload(a.weights, pstep)
        rec = {"kind": "train", "step": pstep, **rst, **{k: ust[k] for k in ("loss", "approx_kl", "clipfrac", "grad_norm", "tokens", "seqs", "skipped_for_memory", "kl_by_mini_local", "batch_version", "behaviour_version", "trained_version", "t_old", "t_update", "t_weights", "t_ckpt", "mem_gib", "t_update_wall") if k in ust},
               "t_reload": round(t_rel, 1), "t_step": round(time.time() - t_start, 1), "schedule": a.schedule}
        jlog("steps.jsonl", rec)
        say(f"step {pstep}: rollout {rst['t_rollout']}s (v{rst['policy_version']}, kept {rst['kept']}/{rst['rolled']}) update {ust['t_update_wall']}s reload {t_rel:.1f}s | any {rst['any_correct']} acc {rst['acc']} "
            f"score {rst['team_reward']} clusters {rst['clusters']} tokens {rst['team_tokens']} | kl {ust['approx_kl']:.5f} (first {(ust.get('kl_by_mini_local') or [0])[0]:.5f}, old log-probs v{ust.get('behaviour_version')}) clip {ust['clipfrac']:.4f} gnorm {ust['grad_norm']:.3f}")
        if a.val_every and VAL and pstep % a.val_every == 0:
            val_task = asyncio.ensure_future(validate(pool, pstep))

    for step in range(a.start_step + 1, a.steps + 1):
        t_start = time.time()
        groups, rst = await rollout(pool, step)
        if pending:                       # lag1: the previous update ran during this rollout
            await finish(pending); pending = None
        if not groups:
            say(f"step {step}: nothing to train on, skipped"); continue
        p = (step, asyncio.ensure_future(update(make_batch(groups, step, rst["policy_version"]), step)), rst, t_start)
        if a.schedule == "sync":
            await finish(p)
        else:
            pending = p
    if pending:
        await finish(pending)
    if val_task:
        await val_task
    open(os.path.join(IO, "stop"), "w").close()
    if AFTER.get("p") is not None:
        await AFTER["p"].wait()
    say("done")


if __name__ == "__main__":
    asyncio.run(main())
