"""pass@K and approach diversity of one checkpoint on one problem set, from T independent teams per problem.

  python passk.py TEAMS.jsonl --judge-urls http://127.0.0.1:8300/v1,... [--tag NAME] [--strata data/rl/train_difficulty_index.json]
  python passk.py --table DIR [DIR ...]          # one row per *_passk.json found under the directories

TEAMS.jsonl comes from gen_teams.py --teams-per T (ops/passk.sh runs both). With T = 16 teams of 4 agents:

  pass@K, K = 4, 8, 16, 32, 64 agents   the chance that at least one of K/4 teams contains a correct agent. Per problem this is
      (teams)                           1 - C(T - c, k) / C(T, k) with c = teams with a correct agent and k = K/4: the average over
                                        every choice of k of the T teams, so no team is used twice in one draw.
  pass@K, K = 1, 2, 4, ..., 64          single-agent arm only (--no-comm rows: the 4 "members" are independent samples): the same
      (samples)                         formula over the 64 pooled samples. This is the number a team's pass@K is compared with:
                                        a team of 4 against pass@4 of the single-agent model, 2 teams against pass@8, and so on.
  approaches per group of 4             distinct approaches among the 4 solutions of a team (or of 4 independent samples), by the
                                        training judge (same rubric and input as verl_s3/s3_agent_loop.py, S3_JUDGE_STRICT=2):
                                        all solutions except the judge's degenerate cluster, and correct solutions only.
The judge's clusters are cached next to the input (TEAMS.clusters.jsonl), so a rerun only judges what is missing. Teams on
which the judge failed are left out of the diversity columns (counted in judge_fail), never out of pass@K.
Standard errors are over problems (evaluation noise only)."""
import argparse, asyncio, collections, glob, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.dirname(HERE)
for p in (HERE, SYNC, os.path.join(SYNC, "async_rl")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("CLUSTER_PROMPTS", os.path.join(SYNC, "cluster_prompts.py"))
os.environ.setdefault("S3_JUDGE_STRICT", "2")


def pass_at(n, c, k):
    """P(at least one success among k of n draws without replacement, c of the n being successes)"""
    return 1.0 - math.comb(n - c, k) / math.comb(n, k) if k <= n else None


def mean_se(xs):
    xs = [x for x in xs if x is not None]
    if not xs: return None
    m = sum(xs) / len(xs)
    return {"mean": round(m, 4), "se": round((sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1) / len(xs)) ** 0.5, 4), "n": len(xs)}


def summarise(rows, clusters):
    """rows: gen_teams.py rows of one problem set; clusters: {(id, team): [cluster ids] or None when the judge failed}"""
    by = collections.defaultdict(list)
    for r in rows: by[r["id"]].append(r)
    solo = bool(rows[0].get("no_comm")); n = rows[0]["n"]
    T = min(len(v) for v in by.values())          # teams per problem (the smallest, if some teams failed to run)
    out = {"problems": len(by), "teams_per_problem": T, "team_size": n, "mode": "solo" if solo else "team", "teams_run": len(rows)}
    per = {}
    for pid, teams in by.items():
        teams = sorted(teams, key=lambda r: r["team"])[:T]
        ok = [[int(a["correct"]) for a in r["agents"]] for r in teams]
        per[pid] = {"teams_ok": sum(max(o) for o in ok), "agents_ok": sum(map(sum, ok))}
    ks = [k for k in (1, 2, 4, 8, 16, 32, 64) if k <= T]
    out["pass_at_agents_by_teams"] = {str(n * k): mean_se([pass_at(T, p["teams_ok"], k) for p in per.values()]) for k in ks}
    if solo:      # independent samples: pool them
        out["pass_at_samples"] = {str(k): mean_se([pass_at(n * T, p["agents_ok"], k) for p in per.values()]) for k in (1, 2, 4, 8, 16, 32, 64, 128) if k <= n * T}
    A = [a for r in rows for a in r["agents"]]
    out["agent_accuracy"] = round(sum(int(a["correct"]) for a in A) / len(A), 4)
    out["tokens_per_agent"] = round(sum(a["gen_tokens"] for a in A) / len(A), 1)
    out["messages_sent_per_agent"] = round(sum(a["n_send"] for a in A) / len(A), 3)
    out["messages_read_per_agent"] = round(sum(a["n_recv"] for a in A) / len(A), 3)
    out["own_finish"] = round(sum(a["finish"] == "stop" for a in A) / len(A), 3)
    dall, dcor, ncor, fail = [], [], [], 0
    for r in rows:
        cl = clusters.get((r["id"], r["team"]))
        if cl is None:
            fail += (r["id"], r["team"]) in clusters; continue
        sc = [int(a["correct"]) for a in r["agents"]]
        dall.append(len({c for c in cl if c != 100})); dcor.append(len({c for c, s in zip(cl, sc) if s and c != 100})); ncor.append(sum(sc))
    m = lambda xs: round(sum(xs) / len(xs), 4) if xs else None
    out["diversity"] = {"teams_judged": len(dall), "judge_fail": fail,
                        "approaches_all": m(dall),                                              # distinct approaches among the 4 solutions, right or wrong
                        "approaches_correct": m(dcor),                                          # distinct approaches among the correct solutions, all teams
                        "approaches_correct_given_1plus": m([d for d, c in zip(dcor, ncor) if c >= 1]),   # ... teams with at least one correct agent
                        "approaches_correct_given_2plus": m([d for d, c in zip(dcor, ncor) if c >= 2]),   # ... teams with at least two (more than one is possible)
                        "share_2plus_correct_approaches": m([d >= 2 for d in dcor]),            # teams with two or more distinct correct approaches
                        "correct_agents_per_team": m(ncor)}
    out["per_problem"] = per
    return out


async def judge(rows, cache_path, urls, conc):
    from openai import AsyncOpenAI
    from rl_judge import cluster_one, JudgeFailed
    from gen_sync import SUFFIX
    clusters = {}
    if os.path.exists(cache_path):
        for l in open(cache_path):
            d = json.loads(l); clusters[(d["id"], d["team"])] = None if d["judge_fail"] else d["clusters"]
    todo = [r for r in rows if (r["id"], r["team"]) not in clusters]
    if not todo: return clusters
    if not urls: sys.exit(f"{len(todo)} teams are not judged yet: pass --judge-urls")
    cls = [(AsyncOpenAI(base_url=u.strip(), api_key=os.environ.get("JUDGE_API_KEY") or "EMPTY", timeout=900), asyncio.Semaphore(conc)) for u in urls.split(",") if u.strip()]
    f = open(cache_path, "a"); done = [0]

    async def one(i, r):
        cl = await cluster_one(*cls[i % len(cls)], r["problem"] + "\n" + SUFFIX, [a["text"] or "" for a in r["agents"]], "judge")
        bad = isinstance(cl, JudgeFailed); clusters[(r["id"], r["team"])] = None if bad else list(cl)
        f.write(json.dumps({"id": r["id"], "team": r["team"], "clusters": list(cl), "judge_fail": int(bad)}) + "\n"); f.flush()
        done[0] += 1
        if done[0] % 500 == 0: print(f"judged {done[0]}/{len(todo)}", flush=True)
    await asyncio.gather(*(one(i, r) for i, r in enumerate(todo)))
    return clusters


def table(dirs):
    files = sorted(f for d in dirs for f in (glob.glob(os.path.join(d, "**", "*_passk.json"), recursive=True) if os.path.isdir(d) else [d]))
    f3 = lambda x: "  –  " if x is None else f"{x:.3f}"
    print("| checkpoint | set | mode | teams/problem | pass@4 | pass@8 | pass@16 | pass@32 | pass@64 | agent accuracy | approaches, all | correct approaches, teams with 1+ correct | teams with 2+ correct approaches | messages sent | tokens/agent |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in files:
        d = json.load(open(f))
        for name, s in [("", d)] + [(f" [{k}]", v) for k, v in d.get("strata", {}).items()]:
            # single-agent rows: pooled samples (same expectation as groups of 4, less noise); team rows: whole teams
            pa = s.get("pass_at_samples") or s["pass_at_agents_by_teams"]
            dv = s["diversity"]
            print(f"| {d['tag']} | {d['set']}{name} | {s['mode']} | {s['teams_per_problem']} | " + " | ".join(f3((pa.get(k) or {}).get("mean")) for k in ("4", "8", "16", "32", "64")) +
                  f" | {f3(s['agent_accuracy'])} | {f3(dv['approaches_all'])} | {f3(dv['approaches_correct_given_1plus'])} | {f3(dv['share_2plus_correct_approaches'])} | {s['messages_sent_per_agent']:.2f} | {s['tokens_per_agent']:.0f} |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("teams", nargs="*"); ap.add_argument("--table", action="store_true")
    ap.add_argument("--judge-urls", default=""); ap.add_argument("--conc", type=int, default=24, help="judge requests in flight per URL")
    ap.add_argument("--tag", default=""); ap.add_argument("--set", default=""); ap.add_argument("--out", default="")
    ap.add_argument("--strata", default="", help="difficulty index with heldout_counts: adds the three difficulty strata of held-out Polaris")
    a = ap.parse_args()
    if a.table:
        table(a.teams); sys.exit(0)
    path = a.teams[0]
    rows = [json.loads(l) for l in open(path)]
    stem = path[:-6] if path.endswith(".jsonl") else path
    clusters = asyncio.run(judge(rows, stem + ".clusters.jsonl", a.judge_urls, a.conc))
    res = {"tag": a.tag or os.path.basename(os.path.dirname(os.path.abspath(path))), "set": a.set or os.path.basename(stem), **summarise(rows, clusters)}
    if a.strata and os.path.exists(a.strata):
        hc = json.load(open(a.strata)).get("heldout_counts", {})
        if any(r["id"] in hc for r in rows):
            res["strata"] = {}
            for name, lo, hi in (("hard: 0 of 4 base agents", 0, 0), ("medium: 1-2 of 4", 1, 2), ("easy: 3-4 of 4", 3, 4)):
                sub = [r for r in rows if r["id"] in hc and lo <= hc[r["id"]] <= hi]
                if sub:
                    s = summarise(sub, clusters); s.pop("per_problem"); res["strata"][name] = s
    out = a.out or stem + "_passk.json"
    json.dump(res, open(out, "w"), indent=1)
    table([out])
