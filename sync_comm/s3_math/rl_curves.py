"""Per-step training and evaluation curves of the s3_math RL runs, as two JSON files ({rows, meta}) for plotting.

  python3 rl_curves.py [OUT_DIR]        (default runs/rl_curves)

train.json: one row per arm and training step (64 teams on the step's 8 Polaris problems), from logs/<run>/teams/train_teams.jsonl
            and the trainer's own numbers (entropy, loss, gradient norm) from logs/<run>/train.log.
val.json:   one row per arm and in-training evaluation (MATH-500 val, 100 teams, every 10 steps), from val_teams.jsonl.
            Normal MARL trained without a judge, so its approach counts come from runs/rl_div/any_val.jsonl (rl_diversity.py,
            the training judge run offline on the saved transcripts); the DeepSeek counts come from runs/rl_div/*_audit.jsonl.
            Message-board numbers of an evaluation (claims, reports, reads, protocol) are counted from its saved transcripts
            (teams/samples/val_step*_*.json, all 100 teams) with metrics.agent_metrics; training batches only have the logged counts.
The diversity arm is two runs: steps 0-100 on 2x RTX PRO 6000 and steps 100-200 on 4x B300 (weights only, fresh optimizer).
"""
import ast, collections, glob, json, os, re, statistics as S, sys

HERE = os.path.dirname(os.path.abspath(__file__))
L = os.path.expanduser("~/models/s3math_rl/logs")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "runs", "rl_curves")
MARL, DIV = "Normal MARL", "Diversity objective"
# run, arm, step offset, hardware, steps of the run that count, offline approach counts, DeepSeek audit
RUNS = [("s3m_any_s1", MARL, 0, "2x RTX PRO 6000", 200, "any_val.jsonl", "any_val_audit.jsonl"),
        ("s3m_poly_s1", DIV, 0, "2x RTX PRO 6000", 100, None, "poly_val_audit.jsonl"),
        ("s3m_poly_s1_from100", DIV, 100, "4x B300", 100, None, "poly_from100_val_audit.jsonl")]
sys.path.insert(0, HERE)
import metrics  # noqa: E402  (agent_metrics: the protocol counts of one agent's history)
LEN_LAMBDA, N = 0.25, 4
r4 = lambda x: None if x is None else round(float(x), 4)
mean = lambda xs: S.mean(xs) if xs else None


def trainer_log(run):
    """step -> the trainer's numbers for the update made on that step's rollouts (verl logs it as step + 1)."""
    out = {}
    for m in re.finditer(r"step:(\d+) - (.*)", open(f"{L}/{run}/train.log", errors="ignore").read()):
        d = dict(re.findall(r"([\w/]+):(?:np\.\w+\()?(-?[\d.]+(?:[eE][-+]?\d+)?)", m.group(2)))
        if "actor/entropy" in d: out[int(m.group(1)) - 1] = {k: float(v) for k, v in d.items()}
    return out


def by_step(path):
    g = collections.defaultdict(list)
    for l in open(path):
        d = json.loads(l); g[d["step"]].append(d)
    return g


def n_methods(r):
    """DeepSeek's count of methods carried out among the correct solutions."""
    m = r.get("method_of_each")
    if isinstance(m, list) and len(m) == N and all(isinstance(x, int) for x in m): return len({c for c, k in zip(m, r["correct"]) if k and c != 0})
    return int(r.get("distinct_correct_methods", 0))


def board(run, s):
    """Message-board use at one evaluation, from the saved transcripts of its teams."""
    ms, sent_to, read_n, chars = [], 0, 0, []
    for f in glob.glob(f"{L}/{run}/teams/samples/val_step{s}_*.json"):
        d = json.load(open(f)); names = [a["agent_id"] for a in d["agents"]]
        for a in d["agents"]:
            for e in a["events"]:                   # the sample files store event fields as text
                if "t" in e: e["t"] = int(float(e["t"]))
                if "n" in e: e["n"] = int(e["n"])
                if isinstance(e.get("from"), str): e["from"] = ast.literal_eval(e["from"])
            a.setdefault("gen_tokens", 0)
            a["n_bad"] = sum(t["role"] == "tool" and ("Unknown tool" in t["content"] or "Delivery failed" in t["content"]) for t in a["transcript"])
            ms.append(metrics.agent_metrics(a, names))
            chars += [len(e["text"]) for e in a["events"] if e["type"] == "send"]
            read_n += sum(e["n"] for e in a["events"] if e["type"] == "read")
        sent_to += (N - 1) * sum(e["type"] == "send" for a in d["agents"] for e in a["events"])     # every message goes to the 3 teammates
    if not ms: return {}
    m = lambda k: r4(mean([x[k] for x in ms])); nt = sum(x["notif_total"] for x in ms)
    return {"msgs_per_agent": m("n_msgs"), "claims_per_agent": m("n_claims"), "reports_per_agent": m("n_reports"), "reads_per_agent": m("n_reads"),
            "notifications_per_agent": r4(nt / len(ms)), "notif_followed": r4(sum(x["notif_followed"] for x in ms) / nt) if nt else None,
            "multi_claim": r4(mean([x["n_claims"] > 1 for x in ms])), "claim_first": m("claim_first"), "report_true": m("report_true"),
            "template_share": r4(sum(x["n_claims"] + x["n_reports"] for x in ms) / max(1, sum(x["n_msgs"] for x in ms))),
            "protocol_valid": m("protocol_ok"), "msg_chars": r4(mean(chars)), "read_share": r4(read_n / sent_to) if sent_to else None, "board_agents": len(ms)}


train, val = [], []
for run, arm, off, hw, last, div_file, audit_file in RUNS:
    judged = div_file is None                       # the diversity arm logged the judge's count while training
    tl = trainer_log(run)
    for s, g in sorted(by_step(f"{L}/{run}/teams/train_teams.jsonl").items()):
        if s >= last: continue
        t = tl.get(s, {})
        train.append({"arm": arm, "run": run, "hardware": hw, "step": s + off, "teams": len(g),
                      "reward": r4(mean([x["team_reward"] for x in g])), "score_any_len": r4(mean([x["score_any_len"] for x in g])),
                      "score_poly_len": r4(mean([x["score_poly_len"] for x in g])) if judged else None,
                      "any_correct": r4(mean([x["any_correct"] for x in g])), "agent_acc": r4(mean([x["acc"] for x in g])),
                      "distinct_correct": r4(mean([x["clusters_correct"] for x in g])) if judged else None,
                      "tokens_per_agent": r4(mean([x["gen_tokens"] for x in g])), "ended_in_allowance": r4(mean([x["stop"] for x in g])),
                      "msgs_per_agent": r4(mean([x["sends"] for x in g])), "reads_per_agent": r4(mean([x["recv"] for x in g])),
                      "notifications_per_agent": r4(mean([x["pushes"] for x in g])), "adopted_answer": r4(mean([x["adopt"] for x in g])),
                      "entropy": r4(t.get("actor/entropy")), "pg_loss": r4(t.get("actor/pg_loss")), "grad_norm": r4(t.get("actor/grad_norm")),
                      "ppo_kl": None if "actor/ppo_kl" not in t else round(t["actor/ppo_kl"], 7), "step_seconds": r4(t.get("timing_s/step"))})
    off_cl = {}
    if div_file:
        for l in open(f"{HERE}/runs/rl_div/{div_file}"):
            r = json.loads(l); off_cl[(r["step"], r["uid"])] = len({c for c, k in zip(r["clusters"], r["correct"]) if k and c != 100})
    audit = collections.defaultdict(list)
    for l in open(f"{HERE}/runs/rl_div/{audit_file}"):
        r = json.loads(l); audit[r["step"]].append(n_methods(r))
    for s, g in sorted(by_step(f"{L}/{run}/teams/val_teams.jsonl").items()):
        if s > last: continue
        cc = [x["clusters_correct"] if judged else off_cl.get((s, x["uid"])) for x in g]
        have = [(x, c) for x, c in zip(g, cc) if c is not None]
        full = len(have) == len(g)                  # every team of this evaluation has an approach count
        nc = lambda x: round(x["acc"] * N)
        two = [c for x, c in have if nc(x) >= 2]
        val.append({"arm": arm, "run": run, "hardware": hw, "step": s + off, "eval": f"{run}@{s}", "teams": len(g),
                    "any_correct": r4(mean([x["any_correct"] for x in g])), "agent_acc": r4(mean([x["acc"] for x in g])),
                    "tokens_per_agent": r4(mean([x["gen_tokens"] for x in g])), "ended_in_allowance": r4(mean([x["stop"] for x in g])),
                    "score_any_len": r4(mean([x["score_any_len"] for x in g])),
                    "score_poly_len": r4(mean([x["acc"] * c / N * (1 - LEN_LAMBDA * x["len_frac"]) for x, c in have])) if full else None,
                    "distinct_correct": r4(mean([c for _, c in have])) if full else None, "distinct_correct_2plus": r4(mean(two)) if full else None,
                    "judge": "4B judge, in training" if judged else "4B judge, offline",
                    "deepseek_distinct_correct": r4(mean(audit[s])) if audit.get(s) else None, "deepseek_teams": len(audit[s]) if audit.get(s) else None,
                    "adopted_answer": r4(mean([x["adopt"] for x in g])), "logged_msgs_per_agent": r4(mean([x["sends"] for x in g])), **board(run, s)})

os.makedirs(OUT, exist_ok=True)
code = open(os.path.abspath(__file__)).read()
meta = [{"label": "rl_curves.py", "value": code, "type": "code", "lang": "python"},
        {"label": "Input", "value": "~/models/s3math_rl/logs/{s3m_any_s1,s3m_poly_s1,s3m_poly_s1_from100}/ (train.log, teams/*.jsonl); sync_comm/s3_math/runs/rl_div/*.jsonl"}]
for name, rows in (("train", train), ("val", val)):
    json.dump({"rows": rows, "meta": meta}, open(f"{OUT}/{name}.json", "w"))
    print(name, len(rows), "rows ->", f"{OUT}/{name}.json")
