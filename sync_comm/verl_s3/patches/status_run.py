"""one-screen status of the s3team run"""
import collections, json, os, re, subprocess, time
import sys
O = "/workspace/ckpt/" + (sys.argv[1] if len(sys.argv) > 1 else "s3team")
steps = {}
for l in open(f"{O}/train.log", errors="ignore"):
    m = re.search(r"step:(\d+) - ", l)
    if m and "timing_s/step" in l:
        g = lambda k: (re.search(re.escape(k) + r":(?:np\.float64\()?([-0-9.e]+)", l) or [None, "nan"])[1]
        steps[int(m[1])] = {k.split("/")[-1]: float(g(k)) for k in ["timing_s/step", "timing_s/gen", "timing_s/update_actor", "perf/total_num_tokens", "actor/grad_norm", "actor/pg_clipfrac", "actor/ppo_kl", "training/rollout_probs_diff_mean"]}
def agg(path, off):
    by = collections.defaultdict(list)
    if os.path.exists(path):
        for l in open(path):
            r = json.loads(l); by[max(r["step"], 0) + off].append(r)
    return by
tr, va = agg(f"{O}/teams/train_teams.jsonl", 1), agg(f"{O}/teams/val_teams.jsonl", 0)
m = lambda rs, k: sum((r.get(k) or 0) for r in rs) / len(rs)
J = os.path.exists(f"{O}/run.env") and "JUDGE=0" in open(f"{O}/run.env").read()   # judge-free runs: show team pass rate, length and judge-free diversity proxies
fmt = lambda rs: ("teams %3d acc %.3f any %.3f R %.3f lenf %.2f sim4 %.3f answers %.2f send %.2f recv %.2f stop %.2f err %.3f gen %.0f adopt %.2f boxsend %.2f" % (len(rs), m(rs, "acc"), m(rs, "any_correct"), m(rs, "team_reward"), m(rs, "len_frac"), m(rs, "sim4"), m(rs, "answers_distinct"), m(rs, "sends"), m(rs, "recv"), m(rs, "stop"), m(rs, "err"), m(rs, "gen_tokens"), m(rs, "adopt"), m(rs, "boxed_sent")) if J else
    "teams %3d acc %.3f clus %.2f set %.3f send %.2f recv %.2f stop %.2f err %.3f gen %.0f adopt %.2f boxsend %.2f jfail %.3f" % (len(rs), m(rs, "acc"), m(rs, "clusters"), m(rs, "set_score"), m(rs, "sends"), m(rs, "recv"), m(rs, "stop"), m(rs, "err"), m(rs, "gen_tokens"), m(rs, "adopt"), m(rs, "boxed_sent"), m(rs, "judge_fail")))
for v in sorted(va):
    print(f"EVAL after {v:3d} updates: {fmt(va[v])}")
ks = sorted(tr)
for s in ks[:2] + ks[-6:] if len(ks) > 8 else ks:
    t = steps.get(s, {})
    print(f"step {s:3d}: {fmt(tr[s])} | " + (f"{t['step']:.0f}s gen {t['gen']:.0f} upd {t['update_actor']:.0f} tok {t['total_num_tokens']/1e6:.2f}M gnorm {t['grad_norm']:.3f} clip {t['pg_clipfrac']:.4f} kl {t['ppo_kl']:.5f} pdiff {t['rollout_probs_diff_mean']:.4f}" if t else "(in progress)"))
age = time.time() - os.path.getmtime(f"{O}/train.log")
alive = subprocess.run("pgrep -f 'verl[.]trainer[.]main_ppo' | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
df = subprocess.run("df -h /workspace | tail -1 | awk '{print $4}'", shell=True, capture_output=True, text=True).stdout.strip()
print(f"last step {max(steps) if steps else 0}; alive={alive}; log age {age:.0f}s; disk free {df}; watchdog: {open(f'{O}/watchdog.log').read().strip()[-200:] or 'quiet'}")
