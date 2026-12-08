"""Tables and figures for the fair-count rerun (Dec 1 2026 evening): poly and div with ONE diversity count.  python fair_report.py
Reads sync_comm/results/s3_fair (pod yanda-mi355x-6a) and, for the reference rows, the morning runs in s3_rl / s3_rl_B.
Writes tables_fair.md and fig_fair_*.png into sync_comm/results/s3_fair."""
import json
import math
import os

from rl_report import INK, MUTED, RA, RB, curve, first_last, mets, movers, paired, pm, rows, summ, v

HERE = os.path.dirname(os.path.abspath(__file__))
RF = os.path.join(HERE, "../results/s3_fair")
POLY, DIV, TEAM, GREY, PALE = "#E69F00", "#009E73", "#0072B2", "#9aa5b1", "#c9d0d8"
FAM = ("add", "mod", "mul")


def mean_of(ss, k="success"):
    if not all(ss):      # a mean over seeds only when every seed has finished
        return "n/a"
    xs = [s["metrics"][k]["mean"] for s in ss]
    return f"{100 * sum(xs) / len(xs):.1f}"


def bars(plt, panels, data_for, title, path, xlabel="Team success (%)"):
    """Small multiples of horizontal bars; the same rows in every panel, rows named on the axis (no colour-only identity)."""
    fig, axes = plt.subplots(1, len(panels), figsize=(4.7 * len(panels), 0.42 * len(data_for(panels[0][0])) + 1.5), sharey=True, squeeze=False)
    for ax, (key, ptitle) in zip(axes[0], panels):
        data = data_for(key)[::-1]
        ys = range(len(data)); ax.set_ylim(-0.6, len(data) - 0.4)
        have = [(y, d) for y, d in zip(ys, data) if d[1]]
        ax.barh([y for y, _ in have], [100 * d[1]["metrics"]["success"]["mean"] for _, d in have], xerr=[100 * (d[1]["metrics"]["success"]["se"] or 0) for _, d in have],
                color=[d[2] for _, d in have], height=0.62, error_kw={"ecolor": INK, "elinewidth": 1, "capsize": 2})
        for y, d in have:
            m = d[1]["metrics"]["success"]
            ax.text(100 * m["mean"] + 100 * (m["se"] or 0) + 1.5, y, f"{100 * m['mean']:.0f}", va="center", fontsize=9, color=INK)
        ax.set_yticks(list(ys)); ax.set_yticklabels([d[0] for d in data], color=INK); ax.set_xlim(0, 112); ax.set_xlabel(xlabel); ax.set_title(ptitle, loc="left", fontsize=9.5)
        ax.xaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(path, dpi=160); plt.close(fig)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c5cbd3", "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED})
    L = []

    # ------------------------------------------------------------------ setting B: family count in both objectives
    fnB = {"movers": lambda r: sum(d >= 0 for d in r["first_doors"]), "fam_exited": lambda r: len({x for x in (r.get("families") or []) if x}),
           **{f"first_{f}": (lambda r, f=f: sum(x == f for x in (r.get("first_family") or [])) / 4) for f in FAM}}
    KB = ["score", "tokens", "messages", "n_read_messages", "agents_exited", "coverage", "movers", "fam_exited"] + [f"first_{f}" for f in FAM]
    runsB = [("B2_poly_s1", "Polychromic, family count, seed 1", POLY), ("B2_poly_s2", "Polychromic, family count, seed 2", POLY),
             ("B2_div_s1", "Diverse, family count, seed 1", DIV), ("B2_div_s2", "Diverse, family count, seed 2", DIV)]
    cB = {r: curve(RF, r, KB, fn=fnB, max_step=60) for r, _, _ in runsB}
    if any(c["x"] for c in cB.values()):
        L += ["## Setting B, one diversity count (distinct arithmetic families completed with an exit, of 3)", "",
              "Training, first 5 → last 5 steps, per team of 4 (all exits open; all four runs start from the same rebuilt SFT checkpoint):", "",
              "| Run | Steps | Explorers reaching an exit | Families completed per team | First door: addition | modular | multiplication | Messages sent | Tokens per team |", "|---|---|---|---|---|---|---|---|---|"]
        for r, lab, _ in runsB:
            c = cB[r]
            if c["x"]:
                L.append(f"| {lab} | {sum(c['n']) // 64} | {first_last(c, 'agents_exited')} | {first_last(c, 'fam_exited')} | {first_last(c, 'first_add')} | {first_last(c, 'first_mod')} | {first_last(c, 'first_mul')} | {first_last(c, 'messages')} | {c['tokens'][0]:,.0f} → {c['tokens'][-1]:,.0f} |")
        fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.3))
        for ax, (k, title) in zip(axes, [("fam_exited", "Families completed per team (of 3)"), ("agents_exited", "Explorers reaching an exit (of 4)"), ("messages", "Messages sent per team")]):
            for r, lab, col in runsB:
                c = cB[r]
                if c["x"]:
                    ax.plot(c["x"], c[k], color=col, linewidth=2, linestyle="-" if r.endswith("s1") else "--", label=lab)
            ax.set_title(title, loc="left", fontsize=10); ax.set_xlabel("Training step"); ax.yaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.set_ylim(bottom=0); ax.tick_params(length=0)
        axes[0].legend(frameon=False, fontsize=8.5, loc="lower left")
        fig.suptitle("Setting B, both objectives counting families completed (5-step means; solid: seed 1, dashed: seed 2)", x=0.01, ha="left", fontsize=11)
        fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(os.path.join(RF, "fig_fair_B_curves.png"), dpi=160); plt.close(fig)

    cols = [("id_a3000", "All exits open (training distribution)"), ("blocked_a3000", "No exit behind the easy family"), ("sparse_a3000", "One exit")]
    evB = [(RF, "sft_B", "SFT start (rebuilt), no RL", GREY)] + [(RF, r, lab, col) for r, lab, col in runsB]
    refB = [(RB, "sft_B", "Morning: SFT start", GREY), (RB, "B_team_s1", "Morning: normal MARL", TEAM), (RB, "B_poly_s1", "Morning: polychromic, dead-end count", POLY), (RB, "B_div_s1", "Morning: diverse, family count", DIV)]
    if any(summ(res, lab, "id_a3000") for res, lab, _, _ in evB):
        L += ["", "Held-out evaluation (32 trees x 6 seeds = 192 team attempts per cell, temperature 0.7, allowance 3,000, step-60 checkpoints). Team success (%), mean ± standard error over the six seed means:", "",
              "| Policy | " + " | ".join(c[1] for c in cols) + " | Explorers that move | First door: addition / modular / multiplication (%) |", "|---|" + "---|" * (len(cols) + 2)]
        for res, lab, name, _ in evB + refB:
            s = summ(res, lab, "id_a3000")
            if s:
                fam = s.get("family") or {}
                L.append(f"| {name} | " + " | ".join(pm(summ(res, lab, c[0])) for c in cols) + f" | {movers(mets(res, lab, 'id_a3000'))} | " + " / ".join(f"{100 * fam.get(f, {}).get('first_share', float('nan')):.0f}" for f in FAM) + " |")
        L += ["", "The morning rows started from a different SFT run (same recipe; that checkpoint was not kept), so compare them with their own SFT-start row.", "",
              "Mean of the two seeds, team success (%):", "", "| Objective | " + " | ".join(c[1] for c in cols) + " |", "|---|" + "---|" * len(cols)]
        for o, nm in (("poly", "Polychromic, family count"), ("div", "Diverse, family count")):
            L.append(f"| {nm} | " + " | ".join(mean_of([summ(RF, f"B2_{o}_s{sd}", c[0]) for sd in (1, 2)]) for c in cols) + " |")
        L += ["", "Competence, with all three branches forced to one family and every explorer running to its own end (32 trees x 6 seeds x 4 explorers): share of explorers that get through / share of answers that are right.", "",
              "| Policy | Addition (easy) | Modular arithmetic (medium) | Multiplication (hard) |", "|---|---|---|---|"]
        for res, lab, name, _ in evB + refB:
            cells = []
            for f in FAM:
                s = summ(res, lab, f"force_{f}")
                cells.append(f"{(s.get('agents_exited') or 0) / 4:.2f} / {(s.get('family') or {}).get(f, {}).get('answer_acc', float('nan')):.2f}" if s else "n/a")
            if any(c != "n/a" for c in cells):
                L.append(f"| {name} | " + " | ".join(cells) + " |")
        cmp_ = []
        for key, cn in cols:
            for sd in (1, 2):
                cmp_.append((f"Diverse vs polychromic, seed {sd}: {cn}", paired(summ(RF, f"B2_div_s{sd}", key), summ(RF, f"B2_poly_s{sd}", key))))
            for o, nm in (("poly", "Polychromic"), ("div", "Diverse")):
                for sd in (1, 2):
                    cmp_.append((f"{nm} seed {sd} vs SFT start: {cn}", paired(summ(RF, f"B2_{o}_s{sd}", key), summ(RF, "sft_B", key))))
        cmp_ = [c for c in cmp_ if c[1]]
        if cmp_:
            L += ["", "Paired differences in team success over the six evaluation seeds (uncorrected two-sided t test; these compare single training runs):", "", "| Comparison | Difference (points) | p |", "|---|---|---|"]
            L += [f"| {lab} | {100 * d:+.1f} | {pp:.4f} |" for lab, (d, pp) in cmp_]
        bars(plt, cols, lambda key: [(name, summ(res, lab, key), col) for res, lab, name, col in evB],
             "Setting B, both objectives counting families completed: trained with all exits open (192 attempts per bar)", os.path.join(RF, "fig_fair_B_eval.png"))

    # ------------------------------------------------------------------ setting A, 6 of 9 exits: exit count in both objectives
    KA = ["score", "tokens", "messages", "n_read_messages", "first_unique", "distinct_exits", "agents_exited", "room_overlap", "coverage", "term_cov", "movers"]
    fnA = {"movers": lambda r: sum(d >= 0 for d in r["first_doors"])}
    runsA = [(RF, "A6s_poly_s1", "Polychromic, exit count, seed 1", POLY), (RF, "A6s_poly_s2", "Polychromic, exit count, seed 2", POLY),
             (RA, "A6_div_s1", "Diverse, exit count, seed 1 (morning)", DIV), (RF, "A6_div_s2", "Diverse, exit count, seed 2", DIV),
             (RA, "A6_poly_s1", "Polychromic, dead-end count, seed 1 (morning)", PALE), (RA, "A6_team_s1", "Normal MARL, seed 1 (morning)", TEAM)]
    cA = {r: curve(res, r, KA, fn=fnA, max_step=50) for res, r, _, _ in runsA}
    if any(cA[r]["x"] for r in ("A6s_poly_s1", "A6s_poly_s2", "A6_div_s2")):
        L += ["", "## Setting A with 6 of 9 dead ends exits, one diversity count (distinct exits reached, of 4)", "",
              "Every run starts from the same team-SFT checkpoint as the morning runs. Training, first 5 → last 5 steps, per team of 4:", "",
              "| Run | Steps | Explorers reaching an exit | Distinct exits reached | Dead ends stood in | Distinct first doors | Messages sent | Messages read (calls) | Tokens per team | Room overlap |", "|---|---|---|---|---|---|---|---|---|---|"]
        for res, r, lab, _ in runsA:
            c = cA[r]
            if c["x"]:
                L.append(f"| {lab} | {sum(c['n']) // 64} | {first_last(c, 'agents_exited')} | {first_last(c, 'distinct_exits')} | {4 * c['term_cov'][0]:.2f} → {4 * c['term_cov'][-1]:.2f} | {first_last(c, 'first_unique')} | {first_last(c, 'messages')} | {first_last(c, 'n_read_messages')} | {c['tokens'][0]:,.0f} → {c['tokens'][-1]:,.0f} | {first_last(c, 'room_overlap')} |")
        evA = [(RA, "sft_A", "SFT start, no RL", GREY)] + runsA
        L += ["", "Held-out evaluation with one exit (32 trees x 6 seeds = 192 team attempts per cell, temperature 0.7, step-50 checkpoints). Team success (%), mean ± standard error over the six seed means:", "",
              "| Policy | Allowance 2,500 | Allowance 4,000 | Training distribution (6 exits, 2,500) | Explorers that move | Distinct first doors | Exit's first door entered (%) | Messages per team | Room overlap |", "|---|---|---|---|---|---|---|---|---|"]
        for res, lab, name, _ in evA:
            s = summ(res, lab, "sparse_a4000") or summ(res, lab, "sparse_a2500")
            if s:
                L.append(f"| {name} | {pm(summ(res, lab, 'sparse_a2500'))} | {pm(summ(res, lab, 'sparse_a4000'))} | {pm(summ(res, lab, 'dense6_a2500'))} | {movers(mets(res, lab, 'sparse_a4000') or mets(res, lab, 'sparse_a2500'))} | "
                         f"{v(s, 'first_unique')} | {v(s, 'exit_door_covered', '{:.0f}', 100)} | {v(s, 'messages', '{:.1f}')} | {v(s, 'room_overlap', '{:.3f}')} |")
        L += ["", "Mean of the two seeds, team success with one exit (%):", "", "| Objective | Allowance 2,500 | Allowance 4,000 |", "|---|---|---|"]
        for nm, pair in (("Polychromic, exit count", [(RF, "A6s_poly_s1"), (RF, "A6s_poly_s2")]), ("Diverse, exit count", [(RA, "A6_div_s1"), (RF, "A6_div_s2")])):
            L.append(f"| {nm} | " + " | ".join(mean_of([summ(res, lab, k) for res, lab in pair]) for k in ("sparse_a2500", "sparse_a4000")) + " |")
        cmp_ = []
        for key, cn in (("sparse_a4000", "allowance 4,000"), ("sparse_a2500", "allowance 2,500")):
            cmp_ += [(f"Polychromic (exit count) vs diverse, seed 1, {cn}", paired(summ(RF, "A6s_poly_s1", key), summ(RA, "A6_div_s1", key))),
                     (f"Polychromic (exit count) vs diverse, seed 2, {cn}", paired(summ(RF, "A6s_poly_s2", key), summ(RF, "A6_div_s2", key))),
                     (f"Polychromic, exit count vs dead-end count, seed 1, {cn}", paired(summ(RF, "A6s_poly_s1", key), summ(RA, "A6_poly_s1", key)))]
            cmp_ += [(f"{nm} vs SFT start, {cn}", paired(summ(res, lab, key), summ(RA, "sft_A", key))) for res, lab, nm in ((RF, "A6s_poly_s1", "Polychromic (exit count) seed 1"), (RF, "A6s_poly_s2", "Polychromic (exit count) seed 2"), (RF, "A6_div_s2", "Diverse seed 2"))]
        cmp_ = [c for c in cmp_ if c[1]]
        if cmp_:
            L += ["", "Paired differences in team success over the six evaluation seeds (uncorrected two-sided t test; these compare single training runs):", "", "| Comparison | Difference (points) | p |", "|---|---|---|"]
            L += [f"| {lab} | {100 * d:+.1f} | {pp:.4f} |" for lab, (d, pp) in cmp_]
        bars(plt, [("sparse_a2500", "Allowance 2,500 tokens per explorer"), ("sparse_a4000", "Allowance 4,000 tokens per explorer")], lambda key: [(name, summ(res, lab, key), col) for res, lab, name, col in evA],
             "Setting A, trained with 6 of 9 dead ends exits, evaluated on one exit (192 attempts per bar)", os.path.join(RF, "fig_fair_A6_eval.png"), xlabel="Team success with one exit (%)")

    open(os.path.join(RF, "tables_fair.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
