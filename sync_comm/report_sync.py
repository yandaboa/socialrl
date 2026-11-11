"""Metrics for the sync-comm eval. Usage: python report_sync.py RESULTS_DIR OUT_PNG
RESULTS_DIR holds <model>__<set>__<cond>.pkl, .scores.json and (optionally) .clusters.json, cond in indep/private/sync."""
import glob, json, os, pickle, random, re, sys
from itertools import combinations
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

N = 8
SUBSETS = list(combinations(range(N), 4))
CONDS = [("indep", "independent", "#8a8984"), ("private", "tool round, own msg only", "#c9c8c2"), ("sync", "1 sync round", "#2a78d6"), ("sync2", "2 sync rounds (revise)", "#164a8a"),
         ("leader", "coordinator assigns", "#eb6834"), ("insight", "share mid-solve insight", "#2aa876"), ("critique", "see answers, revise", "#8e44ad"), ("async", "async messaging (free)", "#d4a017"), ("async_claim", "async + opening claim", "#8f6b0a"), ("s3", "s3 swarm harness", "#c0392b"), ("s3_nocomm", "s3 prompt, no messaging", "#e6a9a3"), ("s3_n4", "s3 harness, teams of 4", "#922b21"), ("s3_n16", "s3 harness, teams of 16", "#641e16"), ("s3_coord", "s3 + \"coordinate approaches\"", "#7d3c98"), ("s3_coord_min", "\"coordinate approaches\" only", "#bb8fce")]
SETS = [("math_500", "MATH-500"), ("aime25", "AIME25")]
MODELS = [("qwen3_4b_base", "Qwen3-4B-Base"), ("polyepo_500", "Poly-EPO step 500"), ("qwen3_4b", "Qwen3-4B (no think)"), ("qwen3p5_4b_base", "Qwen3.5-4B-Base (think default)"), ("qwen3p5_4b_base_nt", "Qwen3.5-4B-Base (no think)"),
          ("qwen3p5_4b", "Qwen3.5-4B (no think, 4k)"), ("qwen3p5_4b_8k", "Qwen3.5-4B (no think, 8k)"), ("qwen3p5_9b", "Qwen3.5-9B (no think)"), ("qwen3p5_4b_think", "Qwen3.5-4B (think, 12k)"), ("qwen3p5_4b_v019", "Qwen3.5-4B (no think, MI355X vLLM 0.19)"), ("qwen3p5_4b_v029", "Qwen3.5-4B (no think, MI355X vLLM 0.29)"), ("qwen3p5_4b_pod", "Qwen3.5-4B (no think, mi355x-4 pod, vLLM 0.32)")]
KEYS = ["acc", "pass8", "uniq_ans", "uniq", "correct_uniq", "setscore", "tool", "len", "clip", "acc0", "maj", "sends", "recv", "pushes", "waits"]


def boxed(text):
    m = re.findall(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}", text or "")
    return m[-1].replace(" ", "") if m else None


def team_stats(correct, clusters, answers, status, correct0=None):
    N = len(correct)
    SUBSETS = list(combinations(range(N), 4))
    st = {"acc": sum(correct) / N, "pass8": float(any(correct)), "uniq_ans": len(set(a for a in answers if a is not None)),
          "tool": sum(s in ("tool", "raw_tool") for s in status) / N}
    votes = {}
    for a, c in zip(answers, correct):
        if a is not None:
            votes[a] = votes.get(a, 0) + 1
    st["maj"] = float(max(votes.items(), key=lambda kv: kv[1])[0] in {a for a, c in zip(answers, correct) if c}) if votes else 0.0
    if correct0 is not None:
        st["acc0"] = sum(correct0) / N
    if clusters:
        st["uniq"] = len(set(c for c in clusters if c != 100))
        st["correct_uniq"] = len(set(clusters[i] for i in range(N) if correct[i] and clusters[i] != 100))
        st["setscore"] = sum(sum(correct[i] for i in s) / 4 * len(set(clusters[i] for i in s if clusters[i] != 100)) / 4 for s in SUBSETS) / len(SUBSETS)
    return st


def load(d, model, es, cond):
    f = f"{d}/{model}__{es}__{cond}.scores.json"
    if not os.path.exists(f):
        return None
    rows = json.load(open(f))
    data = {r["idx"]: r for r in pickle.load(open(f.replace(".scores.json", ".pkl"), "rb"))}
    cf = f.replace(".scores.json", ".clusters.json")
    cl = json.load(open(cf)) if os.path.exists(cf) else None
    per_problem = []
    for r in rows:
        x = data[r["idx"]]
        n = x.get("n", N)
        teams = [team_stats(r["correct"][t * n:(t + 1) * n], cl[str(r["idx"])][str(t)] if cl else None, [boxed(s) for s in x["texts"][t * n:(t + 1) * n]], x["r1_status"][t * n:(t + 1) * n],
                            r["correct0"][t * n:(t + 1) * n] if "correct0" in r else None) for t in range(len(r["correct"]) // n)]
        pp = {k: sum(s[k] for s in teams) / len(teams) for k in teams[0]} | {"len": sum(r["lens"]) / len(r["lens"]), "clip": sum(f == "length" for f in x["finish"]) / len(r["lens"])}
        if x.get("async"):
            na = len(x["async"])
            pp |= {"sends": sum(a["n_send"] for a in x["async"]) / na, "recv": sum(a["n_recv"] for a in x["async"]) / na, "pushes": sum(a["n_push"] for a in x["async"]) / na, "waits": sum(a["n_wait"] for a in x["async"]) / na}
        if x.get("s3"):
            na = len(x["s3"])
            pp |= {"sends": sum(a["stats"]["n_msg"] for a in x["s3"]) / na, "recv": sum(a["stats"]["n_read"] for a in x["s3"]) / na, "pushes": sum(a["stats"]["n_notif"] for a in x["s3"]) / na, "waits": sum(a["stats"]["n_idle"] for a in x["s3"]) / na}
        per_problem.append(pp)
    return per_problem


def mean_se(pp, k, B=1000):
    vals = [p[k] for p in pp if k in p]
    if not vals:
        return (float("nan"), float("nan"))
    m = sum(vals) / len(vals)
    rng = random.Random(0)
    boots = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(B))
    return m, (boots[int(0.84 * B)] - boots[int(0.16 * B)]) / 2


def main():
    d, out = sys.argv[1], sys.argv[2]
    table = {}
    for model, _ in MODELS:
        for es, _ in SETS:
            for cond, *_ in CONDS:
                pp = load(d, model, es, cond)
                if pp:
                    table[(model, es, cond)] = {k: mean_se(pp, k) for k in KEYS}
    json.dump({"__".join(k): v for k, v in table.items()}, open(out.replace(".png", ".json"), "w"), indent=1)
    for model, mlabel in MODELS:
        for es, slabel in SETS:
            if not any((model, es, c) in table for c, *_ in CONDS):
                continue
            print(f"\n{mlabel} / {slabel}")
            print(f"  {'condition':28s} {'tool-call':>9s} {'mean@1':>7s} {'pass@8':>12s} {'maj@8':>6s} {'uniq answers':>12s} {'clusters':>9s} {'corr.clust':>10s} {'set score':>13s} {'len':>6s} {'clip':>6s} {'acc before critique':>8s}")
            for cond, clabel, _ in CONDS:
                v = table.get((model, es, cond))
                if v:
                    print(f"  {clabel:28s} {v['tool'][0]:9.2f} {v['acc'][0]:7.3f} {v['pass8'][0]:6.3f}±{v['pass8'][1]:.3f} {v['maj'][0]:6.3f} {v['uniq_ans'][0]:12.2f} {v['uniq'][0]:9.2f} {v['correct_uniq'][0]:10.2f} {v['setscore'][0]:7.3f}±{v['setscore'][1]:.3f} {v['len'][0]:6.0f} {v['clip'][0]:6.3f} {v['acc0'][0]:8.3f}")

    models = [m for m in MODELS if any((m[0], es, c) in table for es, _ in SETS for c, *_ in CONDS)]
    metrics = [("acc", "mean@1"), ("pass8", "pass@8 per team"), ("uniq_ans", "distinct final answers per team"), ("uniq", "judge clusters per team"), ("setscore", "Poly-EPO set score")]
    fig, axes = plt.subplots(len(SETS), len(metrics), figsize=(4.4 * len(metrics), 3.8 * len(SETS)), squeeze=False)
    for r, (es, slabel) in enumerate(SETS):
        for c, (k, klabel) in enumerate(metrics):
            ax = axes[r, c]
            for mi, (model, mlabel) in enumerate(models):
                for ci, (cond, clabel, color) in enumerate(CONDS):
                    v = table.get((model, es, cond))
                    if v and v[k][0] == v[k][0]:
                        ax.bar(mi * 8 + ci, v[k][0], yerr=v[k][1], color=color, width=0.8, label=clabel if mi == 0 else None, capsize=2)
            ax.set_xticks([8 * i + 3 for i in range(len(models))]); ax.set_xticklabels([m[1] for m in models], fontsize=7, rotation=15)
            ax.set_title(f"{slabel}: {klabel}", loc="left", fontsize=10)
            ax.grid(True, axis="y", color="#e6e5e0"); ax.set_axisbelow(True)
            ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    axes[0, 0].legend(frameon=False, fontsize=7)
    fig.suptitle("One synchronous tool-call communication round, zero training (T=1.0, teams of 8; error bars = bootstrap SE over problems)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout(); fig.savefig(out, dpi=150)


if __name__ == "__main__":
    main()
