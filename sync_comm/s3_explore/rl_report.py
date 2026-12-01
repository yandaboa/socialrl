"""Tables and figures for the RL runs from the SFT checkpoints (settings A and B).  python rl_report.py
Reads sync_comm/results/s3_rl (setting A, pod yanda-mi355x-s3rl4) and sync_comm/results/s3_rl_B (setting B, pod kernel-test):
  ckpt/<RUN>/teams/{train,val}_teams.jsonl   one line per team per training step / in-training evaluation
  evals/<LABEL>/<NAME>/{summary.json,metrics.jsonl}   held-out evaluations of the final checkpoints and of the SFT starting points
Writes tables_rl.md and fig_rl_*.png into sync_comm/results/s3_rl."""
import collections
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RA, RB = os.path.join(HERE, "../results/s3_rl"), os.path.join(HERE, "../results/s3_rl_B")
ARMS = [("team", "Normal MARL (s³ reward)", "#0072B2"), ("poly", "Polychromic", "#E69F00"), ("div", "Diverse (successful coverage)", "#009E73")]
INK, MUTED = "#1f2933", "#6b7280"


def rows(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


def _find(res, *parts):
    """Path under `res`, or under the other pod's results if it is not there (one setting-A arm ran on the setting-B pod)."""
    for r in (res, RB if res == RA else RA):
        p = os.path.join(r, *parts)
        if os.path.exists(p):
            return p
    return os.path.join(res, *parts)


def summ(res, label, name):
    p = _find(res, "evals", label, name, "summary.json")
    return json.load(open(p)) if os.path.exists(p) else None


def mets(res, label, name):
    return rows(_find(res, "evals", label, name, "metrics.jsonl"))


def pm(s, k="success", pct=True):
    if not s:
        return "n/a"
    v = s["metrics"][k]
    se = v["se"] if v["se"] is not None and not math.isnan(v["se"]) else 0.0
    return f"{100 * v['mean']:.1f} ± {100 * se:.1f}" if pct else f"{v['mean']:.2f}"


def v(s, k, fmt="{:.2f}", scale=1.0):
    if not s:
        return "n/a"
    x = s["metrics"][k]["mean"]
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else fmt.format(scale * x)


def movers(ms):
    """Explorers per team that made at least one move, and that reached an exit."""
    if not ms:
        return "n/a"
    return f"{sum(sum(d >= 0 for d in m['first_doors']) for m in ms) / len(ms):.2f}"


def curve(res, run, keys, bin_=5, fn=None, max_step=10 ** 9):
    by = collections.defaultdict(list)
    for r in rows(_find(res, "ckpt", run, "teams", "train_teams.jsonl")):
        if r["step"] <= max_step:
            by[(r["step"] - 1) // bin_].append(r)
    xs = sorted(by)
    out = {"x": [b * bin_ + (bin_ + 1) / 2 for b in xs], "n": [len(by[b]) for b in xs]}
    for k in keys:
        out[k] = [sum((fn[k](r) if fn and k in fn else r[k]) for r in by[b]) / len(by[b]) for b in xs]
    return out


def paired(a, b, k="success"):
    """Paired difference of two evaluations over the six seed means: (difference, p)."""
    if not a or not b:
        return None
    x, y = a["metrics"][k]["by_seed"], b["metrics"][k]["by_seed"]
    d = [u - w for u, w in zip(x, y)]; n = len(d); mu = sum(d) / n
    sd = math.sqrt(sum((q - mu) ** 2 for q in d) / (n - 1)) if n > 1 else 0.0
    if not sd:
        return mu, float("nan")
    from scipy import stats
    return mu, 2 * stats.t.sf(abs(mu / (sd / math.sqrt(n))), n - 1)


def first_last(c, k):
    return f"{c[k][0]:.2f} → {c[k][-1]:.2f}" if c["x"] else "n/a"


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c5cbd3", "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED})
    L = []

    # ------------------------------------------------------------- setting A (two training distributions)
    for PFX, DESC, DENSE in (("A", "every dead end an exit", "dense_a2500"), ("A6", "6 of the 9 dead ends exits", "dense6_a2500")):
        KA = ["score", "tokens", "messages", "n_read_messages", "first_unique", "distinct_exits", "agents_exited", "room_overlap"]
        fnA = {"movers": lambda r: sum(d >= 0 for d in r["first_doors"])}
        SA = 75                                            # every setting-A arm is evaluated at its step-75 checkpoint
        cA = {a: curve(RA, f"{PFX}_{a}_s1", KA + ["movers"], fn=fnA, max_step=SA) for a, _, _ in ARMS}
        cA2 = {a: curve(RA, f"{PFX}_{a}_s2", KA + ["movers"], fn=fnA, max_step=SA) for a, _, _ in ARMS}
        if any(c["x"] for c in cA.values()):
            L += [f"## Setting A: training with {DESC}", "",
                  "First 5 training steps → last 5 training steps, per team of 4 (64 teams per step, sampled at temperature 1.0, every explorer runs to its own end):", "",
                  "| Arm | Steps | Explorers that move | Explorers reaching an exit | Distinct exits reached | Distinct first doors | Messages sent | Messages read (calls) | Tokens per team | Room overlap |", "|---|---|---|---|---|---|---|---|---|---|"]
            for a, lab, sd, c in [(a, lab, sd, cc[a]) for a, lab, _ in ARMS for sd, cc in ((1, cA), (2, cA2))]:
                if c["x"]:
                    n = sum(c["n"]) // 64
                    L.append(f"| {lab}, seed {sd} | {n} | {first_last(c, 'movers')} | {first_last(c, 'agents_exited')} | {first_last(c, 'distinct_exits')} | {first_last(c, 'first_unique')} | {first_last(c, 'messages')} | {first_last(c, 'n_read_messages')} | {c['tokens'][0]:,.0f} → {c['tokens'][-1]:,.0f} | {first_last(c, 'room_overlap')} |")
            fig, axes = plt.subplots(1, 4, figsize=(15, 3.3))
            for ax, (k, title) in zip(axes, [("movers", "Explorers that move (of 4)"), ("distinct_exits", "Distinct exits reached per team"), ("n_read_messages", "read_messages calls per team"), ("tokens", "Tokens generated per team")]):
                for a, lab, col in ARMS:
                    c = cA[a]
                    if c["x"]:
                        ax.plot(c["x"], c[k], color=col, linewidth=2, label=lab)
                    if cA2[a]["x"]:
                        ax.plot(cA2[a]["x"], cA2[a][k], color=col, linewidth=1.2, linestyle=(0, (4, 2)))
                ax.set_title(title, loc="left", fontsize=10); ax.set_xlabel("Training step"); ax.yaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.set_ylim(bottom=0); ax.tick_params(length=0)
            axes[0].legend(frameon=False, fontsize=8.5, loc="lower left")
            fig.suptitle(f"Setting A, training with {DESC}, from the team-SFT checkpoint (5-step means; solid: seed 1, dashed: seed 2)", x=0.01, ha="left", fontsize=11)
            fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(os.path.join(RA, f"fig_rl_{PFX}_curves.png"), dpi=160); plt.close(fig)

        evA = [("sft_A", "sparse_a{}", "SFT start, no RL", "#9aa5b1"), ("sft_A", "sparse_drop_a{}", "SFT start, deliveries dropped", "#c9d0d8")] + [(f"{PFX}_{a}_s{sd}", "sparse_a{}", f"{lab}, seed {sd}", col) for a, lab, col in ARMS for sd in (1, 2)]
        if any(summ(RA, lab, n.format(2500)) for lab, n, _, _ in evA):
            L += ["", "Held-out evaluation with ONE exit (32 trees x 6 seeds, temperature 0.7, episode stops at the first exit). The allowance is the tokens each explorer may generate; training used 2,500.", "",
                  "| Policy | Success, allowance 2,500 (%) | Success, allowance 4,000 (%) | Success, allowance 8,192 (%) | Explorers that move | Distinct first doors | Exit's first door entered (%) | Messages per team | Read calls per team | Tokens per team | Room overlap |", "|---|---|---|---|---|---|---|---|---|---|---|"]
            for lab, n, name, _ in evA:
                s = summ(RA, lab, n.format(2500))
                if s or summ(RA, lab, n.format(4000)):
                    L.append(f"| {name} | {pm(s)} | {pm(summ(RA, lab, n.format(4000)))} | {pm(summ(RA, lab, n.format(8192)))} | {movers(mets(RA, lab, n.format(2500)))} | {v(s, 'first_unique')} | {v(s, 'exit_door_covered', '{:.0f}', 100)} | "
                             f"{v(s, 'messages', '{:.1f}')} | {v(s, 'n_read_messages', '{:.1f}')} | {v(s, 'tokens_team', '{:,.0f}')} | {v(s, 'room_overlap', '{:.3f}')} |")
            L += ["", f"Same policies on the training distribution ({DESC}, allowance 2,500):", "", "| Policy | Success (%) | Explorers that move | Distinct first doors | Messages per team | Read calls per team | Tokens per team |", "|---|---|---|---|---|---|---|"]
            for lab, name in [("sft_A", "SFT start, no RL")] + [(f"{PFX}_{a}_s{sd}", f"{l}, seed {sd}") for a, l, _ in ARMS for sd in (1, 2)]:
                s = summ(RA, lab, DENSE)
                if s:
                    L.append(f"| {name} | {pm(s)} | {movers(mets(RA, lab, DENSE))} | {v(s, 'first_unique')} | {v(s, 'messages', '{:.1f}')} | {v(s, 'n_read_messages', '{:.1f}')} | {v(s, 'tokens_team', '{:,.0f}')} |")
            cmp = [(f"{l1} vs {l2}, seed {sd}, allowance {alw:,}", paired(summ(RA, f"{PFX}_{x}_s{sd}", f"sparse_a{alw}"), summ(RA, f"{PFX}_{y}_s{sd}", f"sparse_a{alw}")))
                   for sd in (1, 2) for alw in (4000, 2500) for x, l1, y, l2 in (("div", "Diverse", "team", "normal MARL"), ("poly", "Polychromic", "team", "normal MARL"))]
            cmp += [(f"{l1} vs SFT start, seed 1, allowance 4,000", paired(summ(RA, f"{PFX}_{x}_s1", "sparse_a4000"), summ(RA, "sft_A", "sparse_a4000"))) for x, l1 in (("div", "Diverse"), ("poly", "Polychromic"), ("team", "Normal MARL"))]
            cmp = [c for c in cmp if c[1]]
            if cmp:
                L += ["", "Paired differences in one-exit success over the six evaluation seeds (uncorrected two-sided t test):", "", "| Comparison | Difference (points) | p |", "|---|---|---|"]
                L += [f"| {lab} | {100 * d:+.1f} | {pp:.4f} |" for lab, (d, pp) in cmp]
            alws = [a for a in (2500, 4000, 8192) if any(summ(RA, lab, n.format(a)) for lab, n, _, _ in evA)]
            fig, axes = plt.subplots(1, len(alws), figsize=(5.2 * len(alws), 3.2), sharey=True, squeeze=False)
            for ax, alw in zip(axes[0], alws):
                data = [(name.replace(", seed 1", ""), summ(RA, lab, n.format(alw)), col, summ(RA, lab.replace("_s1", "_s2"), n.format(alw)) if lab.endswith("_s1") else None) for lab, n, name, col in evA if not lab.endswith("_s2")][::-1]
                ys = range(len(data))                 # the same rows in every panel; a policy without this evaluation leaves its row empty
                ax.set_ylim(-0.6, len(data) - 0.4)
                have = [(y, d) for y, d in zip(ys, data) if d[1]]
                ax.barh([y for y, _ in have], [100 * d[1]["metrics"]["success"]["mean"] for _, d in have], xerr=[100 * (d[1]["metrics"]["success"]["se"] or 0) for _, d in have], color=[d[2] for _, d in have], height=0.62, error_kw={"ecolor": INK, "elinewidth": 1, "capsize": 2})
                for y, d in have:
                    m = d[1]["metrics"]["success"]
                    ax.text(100 * m["mean"] + 100 * (m["se"] or 0) + 1.5, y, f"{100 * m['mean']:.0f}", va="center", fontsize=9, color=INK)
                    if d[3]:
                        ax.plot([100 * d[3]["metrics"]["success"]["mean"]], [y - 0.22], marker="o", markersize=6, markerfacecolor="white", markeredgecolor=INK, markeredgewidth=1.4, linestyle="none")
                ax.set_yticks(list(ys)); ax.set_yticklabels([d[0] for d in data], color=INK); ax.set_xlim(-3, 110); ax.set_xlabel("Team success with one exit (%)"); ax.set_title(f"Allowance {alw:,} tokens per explorer", loc="left", fontsize=10)
                ax.xaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
            fig.suptitle(f"Setting A: trained with {DESC}, evaluated on one exit (bar: training seed 1, 192 attempts, whiskers: standard error over 6 evaluation seeds; circle: training seed 2)", x=0.01, ha="left", fontsize=11)
            fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(os.path.join(RA, f"fig_rl_{PFX}_eval.png"), dpi=160); plt.close(fig)

    # ------------------------------------------------------------- setting B
    FAM = ("add", "mod", "mul")
    fnB = {**fnA, **{f"first_{f}": (lambda r, f=f: sum(x == f for x in (r.get("first_family") or [])) / 4) for f in FAM},
           "fam_exited": lambda r: len({x for x in (r.get("families") or []) if x})}
    KB = ["score", "tokens", "messages", "n_read_messages", "agents_exited", "movers", "fam_exited"] + [f"first_{f}" for f in FAM]
    SB = 60                                            # every setting-B arm is evaluated at its step-60 checkpoint
    cB = {a: curve(RB, f"B_{a}_s1", KB, fn=fnB, max_step=SB) for a, _, _ in ARMS}
    if any(c["x"] for c in cB.values()):
        L += ["", "## Setting B: math-gated branches, training with every dead end an exit", "",
              "Families on the post-SFT policy: addition is easy, modular arithmetic medium, multiplication hard (see the calibration table). First 5 → last 5 training steps, per team of 4:", "",
              "| Arm | Steps | Explorers that move | Explorers reaching an exit | Families completed per team | First door: addition | modular | multiplication | Messages sent | Tokens per team |", "|---|---|---|---|---|---|---|---|---|---|"]
        for a, lab, _ in ARMS:
            c = cB[a]
            if c["x"]:
                L.append(f"| {lab} | {sum(c['n']) // 64} | {first_last(c, 'movers')} | {first_last(c, 'agents_exited')} | {first_last(c, 'fam_exited')} | {first_last(c, 'first_add')} | {first_last(c, 'first_mod')} | {first_last(c, 'first_mul')} | {first_last(c, 'messages')} | {c['tokens'][0]:,.0f} → {c['tokens'][-1]:,.0f} |")
        fig, axes = plt.subplots(1, 4, figsize=(15, 3.3))
        for ax, (k, title) in zip(axes, [("movers", "Explorers that move (of 4)"), ("fam_exited", "Families completed per team (of 3)"), ("first_add", "Share of explorers entering the easy branch"), ("tokens", "Tokens generated per team")]):
            for a, lab, col in ARMS:
                c = cB[a]
                if c["x"]:
                    ax.plot(c["x"], c[k], color=col, linewidth=2, label=lab)
            ax.set_title(title, loc="left", fontsize=10); ax.set_xlabel("Training step"); ax.yaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.set_ylim(bottom=0); ax.tick_params(length=0)
        axes[0].legend(frameon=False, fontsize=8.5, loc="lower left")
        fig.suptitle("Setting B, training with all exits open from the math-gated team-SFT checkpoint (5-step means)", x=0.01, ha="left", fontsize=11)
        fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(os.path.join(RB if os.path.isdir(RB) else RA, "fig_rl_B_curves.png"), dpi=160); plt.close(fig)

    if summ(RB, "cal", "add_0"):
        L += ["", "Calibration on the post-SFT policy (all three branches forced to one family, every explorer runs to its own end, 32 trees x 4 explorers, allowance 3,000): share of explorers that reach a dead end / share of answers that are right. Levels used: addition 2, modular 4, multiplication 4.", "",
              "| Family | Level 0 | Level 1 | Level 2 | Level 3 | Level 4 |", "|---|---|---|---|---|---|"]
        for f, nm in (("add", "Addition / subtraction"), ("mod", "Modular arithmetic"), ("mul", "Multiplication")):
            cells = []
            for l in range(5):
                c = summ(RB, "cal", f"{f}_{l}")
                cells.append(f"{(c.get('agents_exited') or 0) / 4:.2f} / {(c.get('family') or {}).get(f, {}).get('answer_acc', float('nan')):.2f}" if c else "n/a")
            L.append(f"| {nm} | " + " | ".join(cells) + " |")
    evB = [("sft_B", "SFT start, no RL", "#9aa5b1")] + [(f"B_{a}_s1", lab, col) for a, lab, col in ARMS]
    cols = [("id_a3000", "All exits open (training distribution)"), ("blocked_a3000", "No exit behind the easy family"), ("sparse_a3000", "One exit"), ("blocked_a8192", "No exit behind the easy family, allowance 8,192")]
    if any(summ(RB, lab, "id_a3000") for lab, _, _ in evB):
        L += ["", "Held-out evaluation (32 trees x 6 seeds, temperature 0.7, allowance 3,000 unless stated; episode stops at the first exit). Team success (%):", "",
              "| Policy | " + " | ".join(c[1] for c in cols) + " | Explorers that move | Families entered per team | First door: addition / modular / multiplication (%) |", "|---|" + "---|" * (len(cols) + 3)]
        for lab, name, _ in evB:
            s = summ(RB, lab, "id_a3000")
            if s:
                fam = s.get("family") or {}
                L.append(f"| {name} | " + " | ".join(pm(summ(RB, lab, c[0])) for c in cols) + f" | {movers(mets(RB, lab, 'id_a3000'))} | {s.get('families_first', float('nan')):.2f} | " + " / ".join(f"{100 * fam.get(f, {}).get('first_share', float('nan')):.0f}" for f in FAM) + " |")
        L += ["", "Competence, measured with all three branches forced to one family and every explorer running to its own end (32 trees x 6 seeds x 4 explorers): share of explorers that get through / share of answers that are right.", "",
              "| Policy | Addition (easy) | Modular arithmetic (medium) | Multiplication (hard) |", "|---|---|---|---|"]
        for lab, name, _ in evB:
            cells = []
            for f in FAM:
                s = summ(RB, lab, f"force_{f}")
                cells.append(f"{(s.get('agents_exited') or 0) / 4:.2f} / {(s.get('family') or {}).get(f, {}).get('answer_acc', float('nan')):.2f}" if s else "n/a")
            if any(c != "n/a" for c in cells):
                L.append(f"| {name} | " + " | ".join(cells) + " |")
        cmpB = [(f"{l1} vs {l2}: {cn}", paired(summ(RB, f"B_{x}_s1", key), summ(RB, f"B_{y}_s1", key))) for key, cn in cols[:3] for x, l1, y, l2 in (("div", "Diverse", "team", "normal MARL"), ("poly", "Polychromic", "team", "normal MARL"), ("div", "Diverse", "poly", "polychromic"))]
        cmpB += [(f"{l1} vs SFT start: {cn}", paired(summ(RB, f"B_{x}_s1", key), summ(RB, "sft_B", key))) for key, cn in cols[1:3] for x, l1 in (("div", "Diverse"), ("poly", "Polychromic"), ("team", "Normal MARL"))]
        cmpB = [c for c in cmpB if c[1]]
        if cmpB:
            L += ["", "Paired differences in team success over the six evaluation seeds (uncorrected two-sided t test):", "", "| Comparison | Difference (points) | p |", "|---|---|---|"]
            L += [f"| {lab} | {100 * d:+.1f} | {pp:.4f} |" for lab, (d, pp) in cmpB]
        have = [c for c in cols if any(summ(RB, lab, c[0]) for lab, _, _ in evB) and c[0] != "blocked_a8192"]
        fig, axes = plt.subplots(1, len(have), figsize=(4.6 * len(have), 3.0), sharey=True, squeeze=False)
        for ax, (key, title) in zip(axes[0], have):
            data = [(name, summ(RB, lab, key), col) for lab, name, col in evB][::-1]
            ys = range(len(data))
            ax.set_ylim(-0.6, len(data) - 0.4)
            have = [(y, d) for y, d in zip(ys, data) if d[1]]
            ax.barh([y for y, _ in have], [100 * d[1]["metrics"]["success"]["mean"] for _, d in have], xerr=[100 * (d[1]["metrics"]["success"]["se"] or 0) for _, d in have], color=[d[2] for _, d in have], height=0.62, error_kw={"ecolor": INK, "elinewidth": 1, "capsize": 2})
            for y, d in have:
                m = d[1]["metrics"]["success"]
                ax.text(100 * m["mean"] + 100 * (m["se"] or 0) + 1.5, y, f"{100 * m['mean']:.0f}", va="center", fontsize=9, color=INK)
            ax.set_yticks(list(ys)); ax.set_yticklabels([d[0] for d in data], color=INK); ax.set_xlim(0, 112); ax.set_xlabel("Team success (%)"); ax.set_title(title, loc="left", fontsize=9.5)
            ax.xaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
        fig.suptitle("Setting B: trained with all exits open, evaluated in and out of distribution (192 attempts per bar)", x=0.01, ha="left", fontsize=11)
        fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(os.path.join(RB, "fig_rl_B_eval.png"), dpi=160); plt.close(fig)

    open(os.path.join(RA, "tables_rl.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
