"""Team success of every seed of every arm on the held-out maze tests (192 episodes each: 32 test mazes x 6 episode seeds).

  python seeds_report.py            # reads ../results/{s3_rl,s3_rl_B,s3_fair,s3_mean,s3_seeds34}/evals/<run>/<test>/summary.json

Seeds 1 and 2 are the Dec 1-2 runs, seeds 3 and 4 the Dec 9 runs (same settings, start checkpoints and evaluations)."""
import json, os, statistics as st

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
ARMS = [("Normal MARL", "team"), ("Average success", "mean"), ("Polychromic (product)", "poly"), ("Sum", "div")]
# setting -> arm -> [(seed label, results subdir, run name)]
RUNS = {"A": {"team": [("1", "s3_rl", "A_team_s1"), ("2", "s3_rl", "A_team_s2")], "poly": [("1", "s3_rl", "A_poly_s1"), ("2", "s3_rl", "A_poly_s2")],
              "div": [("1", "s3_rl", "A_div_s1"), ("2", "s3_rl", "A_div_s2")], "mean": [("1", "s3_mean", "A_mean_s1"), ("2", "s3_mean", "A_mean_s2")]},
        "B": {"team": [("1", "s3_rl_B", "B_team_s1"), ("1r", "s3_mean", "B_team_r1")], "poly": [("1", "s3_fair", "B2_poly_s1"), ("2", "s3_fair", "B2_poly_s2")],
              "div": [("1", "s3_fair", "B2_div_s1"), ("2", "s3_fair", "B2_div_s2")], "mean": [("1", "s3_mean", "B_mean_s1"), ("2", "s3_mean", "B_mean_s2")]}}
NEW = {"A": {"team": "A_team", "poly": "A_poly", "div": "A_div", "mean": "A_mean"}, "B": {"team": "B_team", "poly": "B2_poly", "div": "B2_div", "mean": "B_mean"}}
for s in RUNS:
    for a in RUNS[s]:
        RUNS[s][a] += [(k, "s3_seeds34", f"{NEW[s][a]}_s{k}") for k in ("3", "4")]
TESTS = {"A": [("sparse_a4000", "one exit, allowance 4,000 (out of distribution)"), ("sparse_a2500", "one exit, allowance 2,500 (out of distribution)"), ("dense_a2500", "every dead end an exit (as in training)")],
         "B": [("blocked_a3000", "no exit behind the easy family (out of distribution)"), ("sparse_a3000", "one exit (out of distribution)"), ("id_a3000", "as in training")]}
START = {"A": ("s3_rl", "sft_A"), "B": ("s3_fair", "sft_B")}


def load(sub, run, test):
    f = os.path.join(R, sub, "evals", run, test, "summary.json")
    return json.load(open(f)) if os.path.exists(f) else None


def cell(d, key="success"):
    return None if d is None else 100 * d["metrics"][key]["mean"]


if __name__ == "__main__":
    for s in ("A", "B"):
        for test, what in TESTS[s]:
            d0 = load(*START[s], test)
            print(f"\n**Setting {s}, {what}.** Team success, %." + (f" SFT start: {cell(d0):.1f}." if d0 else ""))
            seeds = ["1", "2", "3", "4"]
            print("| Arm | " + " | ".join(f"seed {k}" for k in seeds) + " | mean | min–max | seeds |\n|---|" + "---|" * (len(seeds) + 3))
            for name, a in ARMS:
                vals = {}
                for k, sub, run in RUNS[s][a]:
                    v = cell(load(sub, run, test))
                    if v is not None: vals.setdefault(k.rstrip("r"), []).append((k, v))
                row, allv = [], []
                for k in seeds:
                    vs = vals.get(k, []); allv += [v for _, v in vs]
                    row.append(" / ".join(f"{v:.1f}" + ("†" if kk.endswith("r") else "") for kk, v in vs) or "–")
                print(f"| {name} | " + " | ".join(row) + (f" | {st.mean(allv):.1f} | {min(allv):.1f}–{max(allv):.1f} | {len(allv)} |" if allv else " | – | – | 0 |"))
    print("\n† setting B, normal MARL: seed 1 was run twice (from the first SFT run and, marked †, from the rebuilt SFT checkpoint that all other setting-B runs start from).")
