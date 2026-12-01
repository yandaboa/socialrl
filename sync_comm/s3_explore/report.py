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
            if os.path.exists(p) and "metrics" in json.load(open(p)):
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
        pos = {}
        for key, lab in ROWS:
            mp = os.path.join(a.res, "eval", f"{key}_d{d}", "metrics.jsonl")
            if (key, d) in S and os.path.exists(mp):
                ms = [json.loads(l) for l in open(mp)]
                ms = [m for m in ms if m["termination"] != "infra_failure"]
                pos[lab] = [(sum(m["success"] for m in ms if m["exit_first_door"] == i), sum(m["exit_first_door"] == i for m in ms)) for i in range(3)]
        if pos:
            L += ["", "Team success (%) by which listed door at the first fork leads to the exit (number of attempts in brackets):", "", "| Policy and condition | 1st listed door | 2nd | 3rd |", "|---|---|---|---|"]
            L += [f"| {lab} | " + " | ".join(f"{100 * x / n:.0f} ({n})" if n else "n/a" for x, n in v) + " |" for lab, v in pos.items()]
        cmp = [("social_sft_comm", "social_sft_nocomm", "Team SFT: messaging on vs removed"), ("social_sft_comm", "social_sft_drop", "Team SFT: messaging on vs deliveries dropped"),
               ("social_sft_comm", "solo_sft_nocomm", "Team SFT with messaging vs solo SFT best of 4"), ("social_sft_comm", "base_comm", "Team SFT vs base model, messaging on")]
        rows = [(lab, paired(S[(x, d)], S[(y, d)])) for x, y, lab in cmp if (x, d) in S and (y, d) in S]
        if rows:
            L += ["", "Paired differences in team success over the six seed means (uncorrected two-sided t test):", "", "| Comparison | Difference (points) | d_z | p |", "|---|---|---|---|"]
            L += [f"| {lab} | {100 * mu:+.1f} | {dz:.2f} | {p:.3f} |" for lab, (mu, dz, p) in rows]
    # ---- additions: first-listed tie-break, intermediate checkpoints, what goes with failure
    def one(name):
        p = os.path.join(a.res, "eval", name, "summary.json")
        return json.load(open(p)) if os.path.exists(p) and "metrics" in json.load(open(p)) else None
    extra = [("social_sft_comm_d2", "Random tie-break (main run), messaging on, depth 2"), ("social_first_sft_comm_d2", "First-listed tie-break, messaging on, depth 2"),
             ("social_sft_nocomm_d2", "Random tie-break (main run), messaging removed, depth 2"), ("social_first_sft_nocomm_d2", "First-listed tie-break, messaging removed, depth 2"),
             ("social_sft_comm_d3", "Random tie-break (main run), messaging on, depth 3"), ("social_first_sft_comm_d3", "First-listed tie-break, messaging on, depth 3")]
    if one("social_first_sft_comm_d2"):
        L += ["", "## Tie-break in the demonstrations: random (used) vs first listed door (the spec's proposal)", "",
              "| Team SFT policy and condition | Attempts | Team success (%) | Tokens per team | Moves per team | Distinct first doors | Exit's first door entered (%) | Duplicate claims (%) | Room overlap | First door: 1st / 2nd / 3rd listed |", "|---|---|---|---|---|---|---|---|---|---|"]
        for name, lab in extra:
            s = one(name)
            if s:
                L.append(f"| {lab} | {s['episodes']} ({len(s['seeds'])} seeds) | {pm(s, 'success', True)} | {val(s, 'tokens_team', '{:,.0f}')} | {val(s, 'moves_team', '{:.0f}')} | {val(s, 'first_unique')} | {val(s, 'exit_door_covered', '{:.0f}', 100)} | "
                         f"{val(s, 'dup_claim_rate', '{:.0f}', 100)} | {val(s, 'room_overlap', '{:.3f}')} | {' / '.join(f'{100 * x:.0f}' for x in s['first_door_share'])} |")
    ck = [(u, one(f"social_u{u}_dev_comm_d2")) for u in (10, 25, 50)]
    if any(s for _, s in ck):
        L += ["", "## Team-SFT checkpoints on the depth-2 development trees (messaging on)", "",
              "| SFT updates | Team success (%) | Tokens per team | Invalid tool calls (%) | Messages per team | In the two templates (%) | Delivered copies read (%) | Duplicate claims (%) | Claimer enters its branch (%) | False reports (%) |", "|---|---|---|---|---|---|---|---|---|---|"]
        for u, s in ck:
            if s:
                pc = lambda k: val(s, k, "{:.0f}", 100)
                L.append(f"| {u} | {pm(s, 'success', True)} | {val(s, 'tokens_team', '{:,.0f}')} | {val(s, 'invalid_rate', '{:.1f}', 100)} | {val(s, 'messages', '{:.1f}')} | {pc('template_share')} | {pc('read_share')} | {pc('dup_claim_rate')} | {pc('claim_followed_rate')} | {pc('false_report_rate')} |")
    fp = os.path.join(a.res, "eval", "social_sft_comm_d3", "metrics.jsonl")
    if os.path.exists(fp):
        ms = [json.loads(l) for l in open(fp)]
        ms = [m for m in ms if m["termination"] != "infra_failure"]
        sr = lambda xs: f"{100 * sum(m['success'] for m in xs) / len(xs):.0f}% of {len(xs)}" if xs else "n/a"
        fail = [m for m in ms if not m["success"]]
        L += ["", "## Team SFT at depth 3: what goes with failure", "",
              f"- Teams in which some explorer sent a false exhaustion report: success {sr([m for m in ms if m['false_reports'] > 0])}; teams with none: {sr([m for m in ms if m['false_reports'] == 0])}.",
              f"- Teams that entered the exit's door at the first fork: success {sr([m for m in ms if m['exit_door_covered']])}; teams that did not: {sr([m for m in ms if not m['exit_door_covered']])}.",
              f"- Failed teams ({len(fail)}): {sum(m['agents_out_of_budget'] for m in fail) / max(1, len(fail)):.1f} of 4 explorers out of tokens on average; furthest explorer reached {100 * sum(m['progress'] for m in fail) / max(1, len(fail)):.0f}% of the way to the exit; "
              f"{100 * sum(m['false_reports'] > 0 for m in fail) / max(1, len(fail)):.0f}% had a false report."]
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
