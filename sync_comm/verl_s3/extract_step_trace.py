"""Align the GPU sampler trace with every GPU activity of one training step -> JSON for the page.
Usage: python extract_step_trace.py OUT_DIR TRAIN_STEP OUT_JSON
- gpu_util.csv: sysfs gpu_busy_percent + VRAM for GPU0..3 every 0.5 s (absolute unix time)
- teams/train_teams.jsonl: per team absolute start (t_start_abs), rollout end (t_start_abs + t_rollout), judged (t_done)
- train.log: verl phase durations for the step; phases after generation are chained from the last team judged
  (verl logs durations, not timestamps; the measured busy trace shows where they really fall)."""
import csv, json, re, sys
out, step, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3]
teams = [json.loads(l) for l in open(f"{out}/teams/train_teams.jsonl")]
teams = [r for r in teams if max(r["step"], 0) + 1 == step and r.get("t_start_abs")]
assert teams, "no teams with absolute times for that step"
T0 = min(r["t_start_abs"] for r in teams)
tm = {}
for l in open(f"{out}/train.log", errors="ignore"):
    m = re.search(r"step:(\d+) -", l)
    if m and int(m[1]) == step and "timing_s/step" in l:
        for k in ["gen", "old_log_prob", "adv", "update_actor", "update_weights", "step"]:
            mm = re.search(r"timing_s/" + k + r":(?:np\.float64\()?([-0-9.e]+)", l)
            if mm:
                tm[k] = float(mm[1])
        for k in ["early_logprob/frac_done_early", "early_logprob/time_during_gen", "early_logprob/calls"]:
            mm = re.search(re.escape(k) + r":(?:np\.float64\()?([-0-9.e]+)", l)
            if mm:
                tm[k] = float(mm[1])
last_judged = max(r["t_done"] for r in teams) - T0
gen_end = max(last_judged, tm.get("gen", last_judged))
phases, t = [], gen_end
for k, label in [("old_log_prob", "old log-probs (trainer fwd)"), ("adv", "advantages"), ("update_actor", "update (trainer fwd+bwd+Adam)"), ("update_weights", "weight push to vLLM")]:
    d = tm.get(k, 0.0)
    phases.append({"k": k, "label": label, "start": round(t, 2), "end": round(t + d, 2)})
    t += d
step_end = t
rows = []
for r in csv.DictReader(open(f"{out}/gpu_util.csv")):
    x = float(r["t"]) - T0
    if -5 <= x <= step_end + 15:
        rows.append([round(x, 2)] + [int(r[f"busy{g}"]) for g in range(4)] + [int(r[f"vram{g}"]) for g in range(4)])
res = {"step": step, "timing": tm, "gen_end": round(gen_end, 2), "last_judged": round(last_judged, 2), "step_end": round(step_end, 2),
       "teams": sorted([[round(r["t_start_abs"] - T0, 2), round(r["t_start_abs"] - T0 + r["t_rollout"], 2), round(r["t_done"] - T0, 2)] for r in teams], key=lambda x: x[1]),
       "agent_ends": sorted(round(r["t_start_abs"] - T0 + a, 2) for r in teams for a in r.get("agent_ends", [])),
       "phases": phases, "trace": rows}
json.dump(res, open(dst, "w"))
print(f"step {step}: {len(teams)} teams, {len(res['agent_ends'])} agent ends, {len(rows)} samples, gen_end {gen_end:.1f}s, step_end {step_end:.1f}s, timing {tm}")
