"""Tables and figures from pulled results.  python report.py [--res ../results/s3_explore]
Reads RES/runs/*/train_log.jsonl and RES/eval/*/summary.json; writes RES/tables.md, RES/fig_success.png, RES/fig_sft_loss.png."""
import argparse
import json
import math
import os

ROWS = [("base_comm", "Base model, messaging on"), ("base_nocomm", "Base model, messaging removed (best of 4)"), ("solo_sft_nocomm", "Solo SFT, best of 4 (no messaging)"),
        ("social_sft_comm", "Team SFT, messaging on"), ("social_sft_drop", "Team SFT, deliveries dropped"), ("social_sft_nocomm", "Team SFT, messaging removed")]


def load(res):
    out = {}
    for key, _ in ROWS:
        for d in (2, 3):
            p = os.path.join(res, "eval", f"{key}_d{d}", "summary.json")
            if os.path.exists(p):
                out[(key, d)] = json.load(open(p))
    return out


def pm(s, k, pct=False, nd=2):
    v = s["metrics"][k]
    if v["mean"] is None or (isinstance(v["mean"], float) and math.isnan(v["mean"])):
        return "n/a"
    se = v["se"] if v["se"] is not None and not math.isnan(v["se"]) else 0.0
    return f"{100 * v['mean']:.1f} ± {100 * se:.1f}" if pct else f"{v['mean']:.{nd}f} ± {se:.{nd}f}"


def val(s, k, fmt="{:.2f}", scale=1.0):
    v = s["metrics"][k]["mean"]
    return "n/a" if v is None or (isinstance(v, float) and math.isnan(v)) else fmt.format(scale * v)


def paired(a, b, k="success"):
    """Paired comparison of two conditions over the six seed means: mean difference, standardized effect d_z, two-sided p."""
    x, y = a["metrics"][k]["by_seed"], b["metrics"][k]["by_seed"]
    d = [u - v for u, v in zip(x, y)]
    n = len(d); mu = sum(d) / n
    sd = math.sqrt(sum((v - mu) ** 2 for v in d) / (n - 1)) if n > 1 else float("nan")
    if not sd:
        return mu, float("nan"), float("nan")
    t = mu / (sd / math.sqrt(n))
    try:
        from scipy import stats
        p = 2 * stats.t.sf(abs(t), n - 1)
    except Exception:
        p = float("nan")
    return mu, mu / sd, p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--res", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "../results/s3_explore"))
    a = ap.parse_args()
    S = load(a.res)
    L = []
    # ---- SFT
    L += ["## SFT training", "", "| Run | Histories | Updates | Train loss: update 1 / 10 / 25 / 50 | Validation loss: update 0 / 10 / 25 / 50 | Supervised tokens per update | Pack occupancy | Histories per update | Distinct histories seen | Minutes |", "|---|---|---|---|---|---|---|---|---|---|"]
    logs = {}
    for run in ("social", "solo"):
        p = os.path.join(a.res, "runs", run, "train_log.jsonl")
        if not os.path.exists(p):
            continue
        rows = [json.loads(l) for l in open(p)]
        logs[run] = rows
        tr = {r["update"]: r for r in rows if "loss" in r}; vl = {r["update"]: r["val_loss"] for r in rows if "val_loss" in r}
        cfg = json.load(open(os.path.join(a.res, "runs", run, "run_config.json")))
        g = lambda d, u: f"{d[u]:.3f}" if u in d else "n/a"
        ups = sorted(tr)
        L.append(f"| {'Team' if run == 'social' else 'Solo'} | {cfg['train_histories']:,} | {len(ups)} | {' / '.join(g({u: tr[u]['loss'] for u in tr}, u) for u in (1, 10, 25, 50))} | {' / '.join(g(vl, u) for u in (0, 10, 25, 50))} | "
                 f"{sum(tr[u]['supervised_tokens'] for u in ups) / len(ups):,.0f} | {sum(tr[u]['pack_occupancy'] for u in ups) / len(ups):.1%} | {sum(tr[u]['histories'] for u in ups) / len(ups):.1f} | "
                 f"{tr[ups[-1]]['distinct_histories_seen']:,} | {sum(tr[u]['seconds'] for u in ups) / 60:.0f} |")
    # ---- evaluation
    for d, name in ((2, "Depth 2 (held-out trees at the SFT depth; 121 rooms, 9 dead ends)"), (3, "Depth 3 (deeper transfer; 391 rooms, 27 dead ends)")):
        if not any(k[1] == d for k in S):
            continue
        L += ["", f"## Evaluation: {name}", "", "32 held-out trees x 6 seeds = 192 team attempts per row, 4 explorers, temperature 0.7; mean ± standard error over the six seed means.", "",
              "| Policy and condition | Team success (%) | Token efficiency | Tokens per team | Moves per team | Invalid tool calls (%) | Distinct first doors | Exit's first door entered (%) | Room overlap | Explorers out of tokens | Furthest progress to exit |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for key, lab in ROWS:
            s = S.get((key, d))
            if s:
                L.append(f"| {lab} | {pm(s, 'success', True)} | {pm(s, 'efficiency')} | {val(s, 'tokens_team', '{:,.0f}')} | {val(s, 'moves_team', '{:.0f}')} | {val(s, 'invalid_rate', '{:.1f}', 100)} | {val(s, 'first_unique')} | "
                         f"{val(s, 'exit_door_covered', '{:.0f}', 100)} | {val(s, 'room_overlap', '{:.3f}')} | {val(s, 'agents_out_of_budget')} | {val(s, 'progress', '{:.0%}')} |")
        L += ["", "Communication (conditions with the messaging tools):", "",
              "| Policy and condition | Messages per team | Claims | Reports | In the two templates (%) | Delivered copies read (%) | Duplicate claims (%) | Claimer enters its branch (%) | Entries after reading a teammate's claim there (%) | ...into a door no read claim named (%) | False reports (%) | Backs out after a report of its branch (%) | First door: 1st / 2nd / 3rd listed |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for key, lab in ROWS:
            s = S.get((key, d))
            if s and not key.endswith("nocomm"):
                pc = lambda k: val(s, k, "{:.0f}", 100)
                L.append(f"| {lab} | {val(s, 'messages', '{:.1f}')} | {val(s, 'claims', '{:.1f}')} | {val(s, 'reports', '{:.1f}')} | {pc('template_share')} | {pc('read_share')} | {pc('dup_claim_rate')} | {pc('claim_followed_rate')} | "
                         f"{pc('informed_entry_share')} | {pc('avoid_rate')} | {pc('false_report_rate')} | {pc('retreat_rate')} | {' / '.join(f'{100 * x:.0f}' for x in s['first_door_share'])} |")
        cmp = [("social_sft_comm", "social_sft_nocomm", "Team SFT: messaging on vs removed"), ("social_sft_comm", "social_sft_drop", "Team SFT: messaging on vs deliveries dropped"),
               ("social_sft_comm", "solo_sft_nocomm", "Team SFT with messaging vs solo SFT best of 4"), ("social_sft_comm", "base_comm", "Team SFT vs base model, messaging on")]
        rows = [(lab, paired(S[(x, d)], S[(y, d)])) for x, y, lab in cmp if (x, d) in S and (y, d) in S]
        if rows:
            L += ["", "Paired differences in team success over the six seed means (uncorrected two-sided t test):", "", "| Comparison | Difference (points) | d_z | p |", "|---|---|---|---|"]
            L += [f"| {lab} | {100 * mu:+.1f} | {dz:.2f} | {p:.3f} |" for lab, (mu, dz, p) in rows]
    open(os.path.join(a.res, "tables.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    INK, MUTED, BAR, HI = "#1f2933", "#6b7280", "#9aa5b1", "#2563a8"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c5cbd3", "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK})
    ds = [d for d in (2, 3) if any(k[1] == d for k in S)]
    if ds:
        fig, axes = plt.subplots(1, len(ds), figsize=(6.2 * len(ds), 3.6), sharey=True, squeeze=False)
        for ax, d in zip(axes[0], ds):
            rows = [(lab, S[(key, d)]["metrics"]["success"], key) for key, lab in ROWS if (key, d) in S][::-1]
            ys = range(len(rows))
            ax.barh(ys, [100 * r[1]["mean"] for r in rows], xerr=[100 * (r[1]["se"] or 0) for r in rows], color=[HI if r[2] == "social_sft_comm" else BAR for r in rows], height=0.62,
                    error_kw={"ecolor": INK, "elinewidth": 1, "capsize": 2})
            for y, r in zip(ys, rows):
                ax.text(100 * r[1]["mean"] + 100 * (r[1]["se"] or 0) + 1.5, y, f"{100 * r[1]['mean']:.0f}", va="center", fontsize=9, color=INK)
            ax.set_yticks(list(ys)); ax.set_yticklabels([r[0] for r in rows]); ax.set_xlim(0, 108); ax.set_xlabel("Team success (%)")
            ax.set_title(f"Depth {d}: {'121 rooms, 9 dead ends' if d == 2 else '391 rooms, 27 dead ends'}", loc="left", fontsize=10.5, color=INK)
            ax.xaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
        fig.suptitle("Finding the exit: 4 explorers, 32 held-out trees x 6 seeds (bars: mean, whiskers: standard error over seeds)", x=0.01, ha="left", fontsize=11)
        fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(os.path.join(a.res, "fig_success.png"), dpi=170); plt.close(fig)
    if logs:
        fig, ax = plt.subplots(figsize=(6.4, 3.4))
        for run, col, lab in (("social", HI, "Team demonstrations"), ("solo", "#b45f06", "Solo demonstrations")):
            if run in logs:
                tr = [(r["update"], r["loss"]) for r in logs[run] if "loss" in r]; vl = [(r["update"], r["val_loss"]) for r in logs[run] if "val_loss" in r]
                ax.plot(*zip(*tr), color=col, linewidth=2, label=f"{lab}: training")
                ax.plot(*zip(*vl), color=col, linewidth=0, marker="o", markersize=6, markerfacecolor="white", markeredgewidth=1.8, label=f"{lab}: validation")
        ax.set_yscale("log"); ax.set_xlabel("SFT update"); ax.set_ylabel("Loss per supervised token (log scale)"); ax.yaxis.grid(True, color="#e5e8ec", linewidth=0.8); ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8.5); ax.set_title("SFT on scripted demonstrations", loc="left", fontsize=10.5)
        fig.tight_layout(); fig.savefig(os.path.join(a.res, "fig_sft_loss.png"), dpi=170); plt.close(fig)


if __name__ == "__main__":
    main()
