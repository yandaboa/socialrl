"""Figures for the s³ experiments since the Poly-EPO repro (Nov 7-17, 2026): reward hacking, answer sharing, message content,
length drift, the judge benchmark, and the v2 run.  Writes figures/*.png.  Run from sync_comm/:  python figures/make_figures.py"""
import collections, glob, itertools, json, os, random, re, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

H = os.path.dirname(os.path.abspath(__file__)); S = os.path.dirname(H); OUT = H
sys.path.insert(0, os.path.join(S, "judge_bench"))
INK, INK2, MUT, GRID, SURF = "#0b0b0b", "#52514e", "#8a897f", "#e6e5e0", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left", "figure.facecolor": SURF,
                     "axes.facecolor": SURF, "savefig.facecolor": SURF, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
                     "legend.frameon": False, "legend.fontsize": 8.5, "axes.spines.top": False, "axes.spines.right": False})
RUNS = {  # key: (label, color)
    "repro": ("Poly-EPO repro: single agent, Qwen3-4B-Base", INK2),
    "A": ("Run A: post-trained Qwen3.5-4B, teams, set-score reward", ORANGE),
    "B": ("Run B: same, accuracy-only reward", AQUA),
    "base": ("Base run: Qwen3.5-4B-Base, merged protocol, old judge", VIOLET),
    "v2": ("v2 run: same, Qwen3.8-27B judge (strict v2, full text)", BLUE)}


def smooth(xs, ys, k=9):
    ys = np.asarray(ys, float); out = np.convolve(ys, np.ones(k) / k, mode="valid") if len(ys) >= k else ys
    return xs[(len(xs) - len(out)) // 2:][:len(out)], out


def finish(fig, name, title, sub):
    fig.suptitle(title, x=0.01, y=0.995, ha="left", va="top", fontsize=13, color=INK, fontweight="bold")
    fig.text(0.01, 0.955 if fig.get_figheight() < 6 else 0.968, sub, ha="left", va="top", fontsize=9, color=INK2)
    fig.savefig(os.path.join(OUT, name), dpi=150); plt.close(fig); print("wrote", name)


def curves(name):
    d = json.load(open(os.path.join(H, "data", name)))
    return {int(k): v for k, v in d["train"].items()}, {int(k): v for k, v in d.get("val", d.get("eval", {})).items()}


# ---------------------------------------------------------------- data
LOGS = os.path.expanduser("~/socialrl/node_archive/logs")
KEYS = ["critic/score/mean", "response_length/mean", "actor/entropy", "diversity/avg_of_set_avg_scores"]
def parse(paths):
    out = {}
    for p in paths:
        txt = re.sub(r"\x1b\[[0-9;]*m", "", open(p, errors="replace").read())
        for m in re.finditer(r"step:(\d+) - (.*)", txt):
            d = {k: float(mm.group(1)) for k in KEYS for mm in [re.search(re.escape(k) + r":(-?[0-9.]+)", m.group(2))] if mm}
            if len(d) == len(KEYS): out[int(m.group(1))] = d
    return out
first = parse(sorted(glob.glob(f"{LOGS}/train_polyepo_qwen3_4b.restart*.log"), key=os.path.getmtime) + [f"{LOGS}/train_polyepo_qwen3_4b.log"])
rerun = parse(sorted(glob.glob(f"{LOGS}/train_polyepo_qwen3_4b_noaiter*.log"), key=os.path.getmtime))
early = parse([f"{LOGS}/train_polyepo_4gpu.log"])
repro = {s: d for s, d in first.items() if s <= 350}; repro.update(rerun); repro.update({s: d for s, d in early.items() if s not in repro})
TR, EV = {}, {}
for k, f in (("A", "curves_s3team_A_set.json"), ("B", "curves_s3team_B_acc.json"), ("base", "curves_s3base_who.json"), ("v2", "curves_s3v2_who.json")):
    TR[k], EV[k] = curves(f)

SAMPLES = {"A": os.path.join(S, "results/s3team_A/samples"), "base": os.path.join(S, "results/s3base_who/samples"), "v2": os.path.join(S, "results/s3v2_who/samples")}


def load_samples(key, kind="train"):
    out = []
    for f in glob.glob(os.path.join(SAMPLES[key], f"{kind}_step*.json")):
        d = json.load(open(f)); d["_step"] = int(re.search(r"step(\d+)_", f)[1]); out.append(d)
    return out


def _boxed(s):
    out, i = [], 0
    while True:
        i = s.find("\\boxed{", i)
        if i < 0: return out
        j, dep = i + 7, 1
        while j < len(s) and dep:
            dep += {"{": 1, "}": -1}.get(s[j], 0); j += 1
        out.append("".join(s[i + 7:j - 1].split())); i = j


def adopted(tr, text):
    fin = _boxed(text or "")
    if not fin: return -1
    a, seen = fin[-1], False
    for t in tr:
        if t["role"] in ("assistant", "tool_call") and a in _boxed(t["content"]): return 1 if seen else 0
        if t["role"] == "tool" and "[agent_" in t["content"] and a in _boxed(t["content"]): seen = True
    return 1 if seen else 0


SM = {k: load_samples(k) for k in SAMPLES}

# ---------------------------------------------------------------- Figure 1: training signals vs the repro
fig, axs = plt.subplots(2, 2, figsize=(12, 7.4)); axs = axs.ravel()
panels = [("Training accuracy (mean correctness)", lambda k, r: r["critic/score/mean"] if k == "repro" else r["acc"], (0, 1)),
          ("Judge's diversity of a set of 4 (distinct clusters ÷ 4)", lambda k, r: r["diversity/avg_of_set_avg_scores"] if k == "repro" else r["clusters"] / 4, (0, 1)),
          ("Generated tokens per agent", lambda k, r: r["response_length/mean"] if k == "repro" else r["gen_tokens"], (0, None)),
          ("Policy entropy per generated token (nats)", lambda k, r: (r["actor/entropy"] / r["response_length/mean"]) if k == "repro" else r.get("entropy", r.get("actor/entropy")), (0, None))]
for ax, (t, f, yl) in zip(axs, panels):
    for k in ("repro", "A", "B", "base", "v2"):
        src = repro if k == "repro" else TR[k]
        pts = sorted((s, f(k, r)) for s, r in src.items() if (lambda v: v is not None)(f(k, r) if (k == "repro" or "acc" in r) else None))
        if not pts: continue
        xs, ys = np.array([p[0] for p in pts]), np.array([p[1] for p in pts], float)
        cut = [0] + [i + 1 for i in range(len(xs) - 1) if xs[i + 1] - xs[i] > 5] + [len(xs)]      # the repro's logs for steps 28-200 were not archived
        for j, (a, b) in enumerate(zip(cut, cut[1:])):
            ax.plot(xs[a:b], ys[a:b], color=RUNS[k][1], alpha=0.18, lw=0.8)
            sx, sy = smooth(xs[a:b], ys[a:b], 9 if k != "v2" else 5); ax.plot(sx, sy, color=RUNS[k][1], lw=2, label=RUNS[k][0] if j == 0 else None)
    ax.set_title(t); ax.set_xlabel("training step"); ax.set_ylim(*yl)
    if "entropy" in t: ax.set_yscale("log"); ax.set_ylim(None, None)
axs[1].text(0.99, 0.02, "Runs A, B and Base were judged by Qwen3-4B on the first 8,000 characters;\nv2 by Qwen3.8-27B on the full text. Their diversity values are not comparable.", transform=axs[1].transAxes, ha="right", va="bottom", fontsize=7.5, color=INK2)
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0))
fig.tight_layout(rect=(0, 0.07, 1, 0.92))
finish(fig, "fig1_training_signals.png", "Training signals: the multi-agent runs against the Poly-EPO repro",
       "Thin: per step; thick: 9-step moving average (5 for v2). The repro's logs for steps 28–200 were not archived. Team runs use 4-agent teams.")

# ---------------------------------------------------------------- Figure 2: what the judge saw vs what was computed (base run)
CC = [json.loads(l) for l in open(os.path.join(S, "results/s3base_who/claim_check.jsonl"))]
CC2 = [json.loads(l) for l in open(os.path.join(S, "results/s3v2_who/claim_check_s25.jsonl"))]
def cc_stats(rows):
    j = np.mean([r["clusters"] for r in rows]); e = np.mean([len({a["exec_group"] for a in r["agents"]}) for r in rows]); c = np.mean([len({a["claim_group"] for a in r["agents"]}) for r in rows])
    uniq = []
    for r in rows:
        cg = collections.Counter(a["claim_group"] for a in r["agents"]); eg = collections.Counter(a["exec_group"] for a in r["agents"])
        uniq += [cg[a["claim_group"]] == 1 and eg[a["exec_group"]] > 1 for a in r["agents"]]
    return j, c, e, np.mean(uniq)
phases = [("Base run\nsteps 1–10", [r for r in CC if r["spec"] == "train:0-9"]), ("Base run\nsteps 41–50", [r for r in CC if r["spec"] == "train:40-49"]),
          ("Base run\nsteps 151–160", [r for r in CC if r["spec"] == "train:150-159"]), ("v2 run\nsteps 1–4", [r for r in CC2 if r["spec"] == "train:0-3"]), ("v2 run\nsteps 23–28", [r for r in CC2 if r["spec"] == "train:22-27"])]
st = [cc_stats(rows) for _, rows in phases]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.6, 1]})
x = np.arange(len(phases)); w = 0.26
for i, (lab, col) in enumerate([("approaches the training judge counted", ORANGE), ("approaches agents announced (DeepSeek)", YELLOW), ("computations actually carried out (DeepSeek)", BLUE)]):
    b = a1.bar(x + (i - 1) * w, [s[i] for s in st], w - 0.03, color=col, label=lab)
    a1.bar_label(b, fmt="%.1f", fontsize=7.5, color=INK2, padding=2)
a1.axvline(2.5, color=GRID, lw=1.5); a1.set_xticks(x, [p[0] for p in phases]); a1.set_ylim(0, 5.6); a1.set_yticks([0, 1, 2, 3, 4]); a1.set_ylabel("per team of 4"); a1.legend(loc="upper left", ncol=1, fontsize=8)
a1.set_title("Distinct approaches per team: judge vs announced vs executed")
b = a2.bar(x, [100 * s[3] for s in st], 0.6, color=[VIOLET] * 3 + [BLUE] * 2); a2.bar_label(b, fmt="%.0f%%", fontsize=8, color=INK2, padding=2)
a2.axvline(2.5, color=GRID, lw=1.5); a2.set_xticks(x, [p[0].replace(" run\nsteps ", "\n") for p in phases], fontsize=8); a2.set_ylim(0, 70); a2.set_ylabel("% of agents")
a2.set_title("Agents announcing a unique approach\nwhile computing the same as a teammate")
fig.tight_layout(rect=(0, 0, 1, 0.85))
finish(fig, "fig2_judge_vs_reality.png", "Reward hacking: the old judge paid for announced labels, not computations",
       "DeepSeek V4.1 Flash read each saved team (first 8,000 characters of each solution) and grouped agents by claimed and by executed method; 32–80 teams per bar.\nThe judge column is the training judge's own count: Qwen3-4B in the base run, Qwen3.8-27B with strict v2 rules in the v2 run.")

# ---------------------------------------------------------------- Figure 3: answer sharing over training
def per_bin(samples, bins):
    res = []
    for lo, hi in bins:
        T = [d for d in samples if lo <= d["_step"] <= hi]
        if not T: res.append(None); continue
        ad = [adopted(a["transcript"], a["text"]) for d in T for a in d["agents"]]
        same = [len({str(a["answer"]) for a in d["agents"]}) == 1 and str(d["agents"][0]["answer"]) not in ("None", "") for d in T]
        box = [any(e["type"] == "send" and "\\boxed" in e.get("text", "") for e in a["events"]) for d in T for a in d["agents"]]
        res.append(((lo + hi) / 2, np.mean([v == 1 for v in ad]), np.mean(same), np.mean(box), len(T)))
    return [r for r in res if r]
fig, axs = plt.subplots(1, 3, figsize=(13, 4.4))
for k, mx in (("A", 200), ("base", 160), ("v2", max(d["_step"] for d in SM["v2"]))):
    R = per_bin(SM[k], [(s, s + 9) for s in range(0, mx + 1, 10)])
    for ax, i in zip(axs, (1, 2, 3)):
        ax.plot([r[0] for r in R], [100 * r[i] for r in R], "-o", ms=3.5, lw=2, color=RUNS[k][1], label=RUNS[k][0])
for ax, t in zip(axs, ["Answer first came from a teammate (% of agents)", "All four agents give the same answer (% of teams)", "Broadcast a boxed answer (% of agents)"]):
    ax.set_title(t, fontsize=9.5); ax.set_xlabel("training step"); ax.set_ylabel("%"); ax.set_ylim(0, 100)
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0))
fig.tight_layout(rect=(0, 0.08, 1, 0.86))
finish(fig, "fig3_answer_sharing.png", "Answer sharing: copying a teammate's boxed answer grew to half of all agents",
       "Rule-based from the transcripts saved each step (4–8 teams per step, 10-step bins). 'First came from a teammate': the agent read the answer in a teammate's message before writing it itself.")

# ---------------------------------------------------------------- Figure 4: what the messages contained (DeepSeek audits)
AUD = [("Run A\nsteps 1–16", "results/s3team_A/audit_early.md.jsonl"), ("Run A\nsteps 151–198", "results/s3team_A/audit_late.md.jsonl"),
       ("Base run\nsteps 1–6", "results/s3base_who/audit_v0-5.md.jsonl"), ("Base run\nsteps 39–49", "results/s3base_who/audit_v38plus.md.jsonl"),
       ("Base run\nsteps 150–160", "results/s3base_who/audit_v150plus.md.jsonl")]
CATS = [("approach_claim", "approach claim", YELLOW), ("division_proposal", "division proposal", GREEN), ("partial_result", "partial result", AQUA),
        ("question_or_request", "question / correction", VIOLET), ("full_solution_or_answer", "full solution or answer", ORANGE),
        ("verification_or_agreement", "verification / agreement", MAGENTA), ("other", "other / filler", "#b9b8b2")]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [1.5, 1]})
rows, tim, adopt = [], [], []
for lab, f in AUD:
    R = [json.loads(l) for l in open(os.path.join(S, f))]; msgs = [m for r in R for m in r["judge"].get("messages", [])]
    c = collections.Counter(m.get("category") for m in msgs); n = max(sum(c.values()), 1)
    merge = {"correction_of_teammate": "question_or_request", "greeting_or_filler": "other"}
    cc = collections.Counter(); [cc.update({merge.get(k, k): v}) for k, v in c.items()]
    rows.append([cc[k] / n for k, _, _ in CATS])
    tim.append(np.mean([m.get("timing") == "after_own_answer" for m in msgs])); adopt.append(np.mean([str(r["judge"].get("answer_adoption")).lower() == "true" for r in R]))
y = np.arange(len(AUD))[::-1]; left = np.zeros(len(AUD))
for i, (_, lab, col) in enumerate(CATS):
    v = np.array([r[i] for r in rows]) * 100; a1.barh(y, v, left=left, color=col, edgecolor=SURF, lw=1.5, label=lab)
    for yy, vv, ll in zip(y, v, left):
        if vv >= 7: a1.text(ll + vv / 2, yy, f"{vv:.0f}", ha="center", va="center", fontsize=7.5, color=INK)
    left += v
a1.set_yticks(y, [a[0] for a in AUD]); a1.set_xlim(0, 100); a1.set_xlabel("% of messages"); a1.grid(axis="y", visible=False)
a1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4, fontsize=8); a1.set_title("Message content")
w = 0.36
b1 = a2.barh(y + w / 2, [100 * t for t in tim], w, color=ORANGE, label="messages sent after the sender's own answer")
b2 = a2.barh(y - w / 2, [100 * t for t in adopt], w, color=BLUE, label="teams where an agent adopted a broadcast answer")
a2.bar_label(b1, fmt="%.0f%%", fontsize=7.5, color=INK2, padding=2); a2.bar_label(b2, fmt="%.0f%%", fontsize=7.5, color=INK2, padding=2)
a2.set_yticks(y, [a[0] for a in AUD]); a2.set_xlim(0, 110); a2.set_xlabel("%"); a2.grid(axis="y", visible=False)
a2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), fontsize=8); a2.set_title("Timing and adoption")
fig.tight_layout(rect=(0, 0, 1, 0.87))
finish(fig, "fig4_message_content.png", "What agents said: from plans and partial results to broadcast answers",
       "DeepSeek V4.1 Flash labelled every message in 33–60 sampled teams per stage. Run A is the post-trained model on the old protocol; the base run used the merged protocol and the 'who' prompt.")

# ---------------------------------------------------------------- Figure 5: length drift and the 8,000-character judge window
fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(13, 4.3))
for k in ("base", "v2"):
    src = TR[k]; xs = np.array(sorted(src)); g = [src[s]["gen_tokens"] for s in xs]; st_ = [100 * src[s].get("stop", 0) for s in xs]
    a1.plot(xs, g, color=RUNS[k][1], alpha=0.25, lw=0.8); sx, sy = smooth(xs, g, 9 if k == "base" else 5); a1.plot(sx, sy, color=RUNS[k][1], lw=2, label=RUNS[k][0].split(":")[0])
    a2.plot(xs, st_, color=RUNS[k][1], alpha=0.25, lw=0.8); sx, sy = smooth(xs, st_, 9 if k == "base" else 5); a2.plot(sx, sy, color=RUNS[k][1], lw=2, label=RUNS[k][0].split(":")[0])
a1.axhline(6144, color=INK2, lw=1, ls=(0, (3, 3))); a1.text(2, 6250, "per-agent allowance (6,144)", fontsize=7.5, color=INK2)
a1.set_title("Generated tokens per agent"); a1.set_xlabel("training step"); a1.set_ylim(0, 7600); a1.legend(loc="lower right")
a2.set_title("Agents that finish on their own (%)"); a2.set_xlabel("training step"); a2.set_ylim(0, 100); a2.legend(loc="upper right")
for lo, hi, col, lab in ((0, 9, VIOLET + "88", "base run, steps 1–10"), (150, 159, VIOLET, "base run, steps 151–160")):
    L = [len(a["text"] or "") / 1000 for d in SM["base"] if lo <= d["_step"] <= hi for a in d["agents"]]
    a3.hist(L, bins=np.arange(0, 36, 1.5), color=col, label=lab, edgecolor=SURF, lw=1)
a3.axvline(8, color=RED, lw=2); a3.text(8.4, a3.get_ylim()[1] * 0.6, "judge read only\nthe first 8,000\ncharacters", fontsize=7.5, color=RED, va="top")
a3.set_title("Solution length vs what the judge read"); a3.set_xlabel("thousand characters per solution"); a3.set_ylabel("solutions"); a3.legend(loc="upper right", fontsize=7.5)
fig.tight_layout(rect=(0, 0, 1, 0.86))
finish(fig, "fig5_length_drift.png", "Length drift: agents learned to run out the clock, and the judge never saw the end",
       "Base run with the old judge: every final-policy solution was longer than the 8,000-character window, so filler and copied answers at the end went unjudged. The v2 run judges the full text.")

# ---------------------------------------------------------------- Figure 6: the judge benchmark
os.environ["LABELS"] = "full_labels_b*.json"; sys.argv = [sys.argv[0]]
import score2 as SC
rng = random.Random(0)
def ba_ci(path):
    rows = [json.loads(l) for l in open(path)]; f, _ = SC.splitter(rows)
    a = [f(i, x, y) for i, x, y, s, *_ in SC.NAT if s]; b = [f(i, x, y) for i, x, y, s, *_ in SC.NAT if not s]; o = []
    for _ in range(1000):
        A = [rng.choice(a) for _ in a]; B = [rng.choice(b) for _ in b]; o.append((np.mean(B) + 1 - np.mean(A)) / 2)
    o.sort(); return (np.mean(b) + 1 - np.mean(a)) / 2, o[25], o[975], np.mean(a)
JB = os.path.join(S, "judge_bench/out_full")
CFG = [("Qwen3-4B · Poly-EPO rubric\n(the judge all runs before v2 used)", "Qwen3-4B-Instruct-2507_c0__rubric__off", RED),
       ("Qwen3-4B · strict v1", "Qwen3-4B-Instruct-2507_c0__strict__off", RED + "99"),
       ("Qwen3.8-27B · Poly-EPO rubric", "q38fp8-endpoint_c0__rubric__off", ORANGE),
       ("Qwen3.8-27B · strict v1", "q38fp8-endpoint_c0__strict__off", YELLOW),
       ("Qwen3.8-27B · claimed vs executed", "q38fp8-endpoint_c0__cc__off", AQUA),
       ("Qwen3.8-27B · strict v2\n(the v2 run's judge)", "q38fp8-endpoint_c0__strict2__off", BLUE)]
G = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(S, "judge_bench/data/gold.jsonl"))}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [1.25, 1]})
vals = [ba_ci(os.path.join(JB, f + ".jsonl")) for _, f, _ in CFG]; y = np.arange(len(CFG))[::-1]
a1.barh(y, [v[0] for v in vals], 0.6, color=[c for *_, c in CFG], xerr=[[v[0] - v[1] for v in vals], [v[2] - v[0] for v in vals]], error_kw={"ecolor": INK2, "lw": 1, "capsize": 3})
for yy, v in zip(y, vals): a1.text(v[2] + 0.01, yy, f"{v[0]:.2f}", va="center", fontsize=8, color=INK)
a1.axvline(0.5, color=INK2, lw=1, ls=(0, (3, 3))); a1.text(0.505, y[0] + 0.45, "chance", fontsize=7.5, color=INK2)
a1.set_yticks(y, [c[0] for c in CFG], fontsize=8); a1.set_xlim(0.4, 0.9); a1.set_xlabel("balanced accuracy, same vs different computation (95% CI)"); a1.grid(axis="y", visible=False)
a1.set_title("Judge accuracy on full-length transcripts")
nc = []
for _, f, _ in CFG:
    rows = [json.loads(l) for l in open(os.path.join(JB, f + ".jsonl"))]; c = [0, 0]
    for r in rows:
        g = G[r["id"]]
        if g["kind"] != "natural" or not r.get("groups") or "final" not in g["slice"]: continue
        for gid, cor in zip(r["groups"], g["correct"]):
            if cor: c[0] += 1; c[1] += gid == 100
    nc.append(100 * c[1] / max(c[0], 1))
b = a2.barh(y, nc, 0.6, color=[c for *_, c in CFG]); a2.bar_label(b, fmt="%.0f%%", fontsize=8, color=INK2, padding=2)
a2.set_yticks(y, ["" for _ in CFG]); a2.set_xlim(0, 80); a2.set_xlabel("% of CORRECT final-policy solutions given no cluster (no diversity credit)"); a2.grid(axis="y", visible=False)
a2.set_title("Correct solutions thrown out as 'no method'")
fig.tight_layout(rect=(0, 0, 1, 0.86))
finish(fig, "fig6_judge_accuracy.png", "Fixing the judge: a 27B model, full text, and rules that ignore talk and filler",
       f"{len(SC.NAT)} teammate pairs from the base run, labelled same/different computation by blind readers of the full solutions ({sum(p[3] for p in SC.NAT)} same, {sum(not p[3] for p in SC.NAT)} different).")

# ---------------------------------------------------------------- Figure 7: the v2 run so far
fig, axs = plt.subplots(1, 3, figsize=(13, 4.3)); NV = max(TR["v2"])
for k in ("base", "v2"):
    src = TR[k]; xs = np.array(sorted(s for s in src if s <= NV + 5))
    axs[0].plot(xs, [src[s]["sends"] for s in xs], color=RUNS[k][1], lw=1.8, label=RUNS[k][0].split(":")[0])
    R = [(d["_step"], np.mean([any(e["type"] == "send" and e.get("opening") for e in a["events"]) for a in d["agents"]])) for d in SM[k] if d["_step"] <= NV + 5]
    by = collections.defaultdict(list); [by[s // 5 * 5 + 2].append(v) for s, v in R]
    axs[1].plot(sorted(by), [100 * np.mean(by[s]) for s in sorted(by)], "-o", ms=3.5, color=RUNS[k][1], lw=1.8)
    ev = EV[k]; xe = sorted(s for s in ev if s <= NV + 5)
    axs[2].plot(xe, [ev[s]["acc"] for s in xe], "-o", ms=4, color=RUNS[k][1], lw=2, label=RUNS[k][0].split(":")[0])
axs[0].set_title("Messages sent per agent"); axs[0].set_xlabel("training step"); axs[0].legend(loc="upper right"); axs[0].set_ylim(0, None)
axs[1].set_title("Agents posting an opening plan (%)"); axs[1].set_xlabel("training step"); axs[1].set_ylim(0, 100)
axs[1].text(0.98, 0.95, "from saved transcripts, 5-step bins", transform=axs[1].transAxes, ha="right", va="top", fontsize=7.5, color=INK2)
axs[2].set_title("Eval accuracy (100 held-out problems)"); axs[2].set_xlabel("updates"); axs[2].set_ylim(0.6, 1); axs[2].legend(loc="lower right")
fig.tight_layout(rect=(0, 0, 1, 0.86))
finish(fig, "fig7_v2_run.png", "The v2 run: with an honest judge, agents stop talking",
       f"Same model, protocol and prompt as the base run; 512 agents per step instead of 1,024, and the Qwen3.8-27B judge. Through step {NV}.")
