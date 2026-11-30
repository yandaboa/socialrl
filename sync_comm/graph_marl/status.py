"""One-screen status of a maze run, from its per-team logs (works on the pod and on the synced local copy).
Usage: python status.py RUN_DIR [--splits d1,d9] [--json OUT.json]
Eval table: one row per (eval step, split). Train table: first 2 and last 6 steps."""
import collections, json, math, os, re, sys

O = sys.argv[1].rstrip("/")
want = sys.argv[sys.argv.index("--splits") + 1].split(",") if "--splits" in sys.argv else None
m = lambda rs, k: sum(float(r.get(k) or 0) for r in rs) / max(1, len(rs))


def load(path):
    by = collections.defaultdict(list)
    if os.path.exists(path):
        for l in open(path):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            by[(r["step"], r["split"])].append(r)
    return by


def branch_entropy(rs):
    """Entropy (bits) of the listed-order position of the first branch chosen, pooled over agents: how spread the population's root choice is."""
    c = collections.Counter(a["first_branch"] for r in rs for a in r["agents"] if a["first_branch"] is not None)
    n = sum(c.values())
    return -sum(v / n * math.log2(v / n) for v in c.values()) if n else 0.0


def by_agent(rs, key="first_branch"):
    """Most common value of `key` for each agent index, and how often the agent picks it (does the population specialise by agent id?)."""
    out = []
    for k in range(max(len(r["agents"]) for r in rs)):
        c = collections.Counter(r["agents"][k][key] for r in rs if len(r["agents"]) > k)
        v, n = c.most_common(1)[0]
        out.append(f"{v}:{n / sum(c.values()):.2f}")
    return " ".join(out)


steps = {}
if os.path.exists(f"{O}/train.log"):
    for l in open(f"{O}/train.log", errors="ignore"):
        s = re.search(r"step:(\d+) - ", l)
        if s and "timing_s/step" in l:
            g = lambda k: float((re.search(re.escape(k) + r":(?:np\.float64\()?([-0-9.e]+|nan)", l) or [None, "nan"])[1])
            steps[int(s[1])] = {k.split("/")[-1]: g(k) for k in ["timing_s/step", "timing_s/gen", "timing_s/update_actor", "actor/grad_norm", "actor/pg_clipfrac", "actor/ppo_kl", "perf/total_num_tokens"]}
va, tr = load(f"{O}/teams/val_teams.jsonl"), load(f"{O}/teams/train_teams.jsonl")
fmt = lambda rs: (f"teams {len(rs):4d} team_succ {m(rs, 'team_success'):.3f} agent_succ {m(rs, 'mean_success'):.3f} cover {m(rs, 'coverage'):.3f} uniq_term {m(rs, 'uniq_terminals'):.2f} uniq_branch {m(rs, 'uniq_branches'):.2f} "
                  f"reach {m(rs, 'reached_terminal'):.2f} overlap {m(rs, 'overlap'):.2f} turns {m(rs, 'turns'):.1f} tok {m(rs, 'gen_tokens'):.0f} bad {m(rs, 'invalid'):.2f}")
out = {"eval": [], "train": []}
for (step, split) in sorted(va):
    rs = va[(step, split)]
    out["eval"].append({"step": step, "split": split, "n": len(rs), **{k: m(rs, k) for k in ("team_success", "mean_success", "coverage", "uniq_terminals", "uniq_branches", "reached_terminal", "overlap", "turns", "gen_tokens", "invalid", "gates_solved", "gates_wrong", "n_msg")}, "branch_entropy": branch_entropy(rs)})
    if want is None or split in want:
        print(f"EVAL step {step:3d} {split:13s} {fmt(rs)}")
ks = sorted({s for s, _ in tr})
for s in ks:
    rs = tr[(s, "train")]; t = steps.get(s, {})
    out["train"].append({"step": s, "n": len(rs), "score": m(rs, "score"), **{k: m(rs, k) for k in ("team_success", "mean_success", "coverage", "uniq_terminals", "uniq_branches", "reached_terminal", "overlap", "turns", "gen_tokens", "invalid", "gates_solved", "gates_wrong", "n_msg")}, "branch_entropy": branch_entropy(rs), **t})
for s in (ks[:2] + ks[-6:] if len(ks) > 8 else ks):
    rs = tr[(s, "train")]; t = steps.get(s, {})
    print(f"step {s:3d}: score {m(rs, 'score'):.3f} {fmt(rs)} | " + (f"{t['step']:.0f}s gen {t['gen']:.0f} upd {t['update_actor']:.0f} gnorm {t['grad_norm']:.3f} kl {t['ppo_kl']:.5f}" if t else "(in progress)"))
if ks:
    rs = tr[(ks[-1], "train")]
    print(f"last train step {ks[-1]}: first-branch entropy {branch_entropy(rs):.2f} bits; per-agent most common terminal (value:share) {by_agent(rs, 'terminal')}")
print(f"logged steps: {max(steps) if steps else 0}; watchdog: {(open(f'{O}/watchdog.log').read().strip()[-160:] if os.path.exists(f'{O}/watchdog.log') else '') or 'quiet'}")
if "--json" in sys.argv:
    json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"))
