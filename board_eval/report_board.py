"""Summarize the zero-training board test. Usage: python report_board.py RESULTS_DIR OUT_PNG
RESULTS_DIR holds <model>__<set>__<cond>.scores.json and .clusters.json (cond in indep/private/board)."""
import glob, json, os, random, sys
from itertools import combinations
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

N = 8
SUBSETS = list(combinations(range(N), 4))
CONDS = [("indep", "independent (no plan)", "#8a8984"), ("private", "own plan only", "#9ec5f4"), ("board", "shared board", "#2a78d6")]
SETS = [("math_500", "MATH-500"), ("aime25", "AIME25")]
MODELS = [("polyepo_500", "Poly-EPO step 500"), ("base", "Qwen3-4B-Base")]


def team_stats(correct, clusters):
    uniq = len(set(c for c in clusters if c != 100))
    setscore = sum(sum(correct[i] for i in s) / 4 * len(set(clusters[i] for i in s if clusters[i] != 100)) / 4 for s in SUBSETS) / len(SUBSETS)
    return {"acc": sum(correct) / N, "pass8": float(any(correct)), "uniq": uniq, "setscore": setscore,
            "correct_uniq": len(set(clusters[i] for i in range(N) if correct[i] and clusters[i] != 100))}


def load(d, model, es, cond):
    f = f"{d}/{model}__{es}__{cond}.scores.json"
    if not os.path.exists(f):
        return None
    rows = json.load(open(f))
    cl = json.load(open(f.replace(".scores.json", ".clusters.json")))
    per_problem = []
    for r in rows:
        teams = [team_stats(r["correct"][t * N:(t + 1) * N], cl[str(r["idx"])][str(t)]) for t in range(len(r["correct"]) // N)]
        per_problem.append({k: sum(x[k] for x in teams) / len(teams) for k in teams[0]} | {"len": sum(r["lens"]) / len(r["lens"]), "clip": sum(l >= 4096 for l in r["lens"]) / len(r["lens"])})
    return per_problem


def mean_se(pp, k, B=1000):
    vals = [p[k] for p in pp]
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
                    table[(model, es, cond)] = {k: mean_se(pp, k) for k in ["acc", "pass8", "uniq", "correct_uniq", "setscore", "len", "clip"]}
    json.dump({"__".join(k): v for k, v in table.items()}, open(out.replace(".png", ".json"), "w"), indent=1)
    for model, mlabel in MODELS:
        for es, slabel in SETS:
            print(f"\n{mlabel} / {slabel}   (8 teams of 8 per problem)")
            print(f"  {'condition':22s} {'mean@1':>8s} {'pass@8':>8s} {'clusters/8':>11s} {'correct clusters':>17s} {'PolyEPO set score':>18s} {'len':>6s} {'clip':>6s}")
            for cond, clabel, _ in CONDS:
                v = table.get((model, es, cond))
                if v:
                    print(f"  {clabel:22s} {v['acc'][0]:8.3f} {v['pass8'][0]:5.3f}±{v['pass8'][1]:.3f} {v['uniq'][0]:11.2f} {v['correct_uniq'][0]:17.2f} {v['setscore'][0]:11.3f}±{v['setscore'][1]:.3f} {v['len'][0]:6.0f} {v['clip'][0]:6.3f}")

    metrics = [("pass8", "pass@8 per team"), ("setscore", "Poly-EPO set score (mean over 4-subsets)"), ("uniq", "judge clusters per team of 8")]
    fig, axes = plt.subplots(len(SETS), len(metrics), figsize=(14, 3.6 * len(SETS)))
    for r, (es, slabel) in enumerate(SETS):
        for c, (k, klabel) in enumerate(metrics):
            ax = axes[r, c]
            for mi, (model, mlabel) in enumerate(MODELS):
                for ci, (cond, clabel, color) in enumerate(CONDS):
                    v = table.get((model, es, cond))
                    if v:
                        ax.bar(mi * 4 + ci, v[k][0], yerr=v[k][1], color=color, width=0.8, label=clabel if mi == 0 else None, capsize=2)
            ax.set_xticks([1, 5]); ax.set_xticklabels([m[1] for m in MODELS])
            ax.set_title(f"{slabel}: {klabel}", loc="left", fontsize=10)
            ax.grid(True, axis="y", color="#e6e5e0"); ax.set_axisbelow(True)
            ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    axes[0, 0].legend(frameon=False, fontsize=8)
    fig.suptitle("Zero-training communication test: forced board protocol (T=1.0, 8 teams x 8 solvers per problem, error bars = bootstrap SE over problems)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout(); fig.savefig(out, dpi=150)


if __name__ == "__main__":
    main()
