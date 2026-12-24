import json, collections, numpy as np
L = "/home/yandabao/models/s3math_rl/logs/"
def groups(run, score):
    g = collections.defaultdict(list)
    for l in open(L + run + "/teams/train_teams.jsonl"):
        r = json.loads(l)
        if r["kind"] != "train": continue
        own, disc = score(r); g[(r["step"], r["problem_uid"])].append((own, own * disc, r["acc"], disc))
    return [np.array(v) for v in g.values() if len(v) == 8]
arms = {"normal MARL (any), Dec 5-6, unfiltered": ("s3m_any_s1", lambda r: (r["any_correct"], 1 - .25 * r["len_frac"])),
        "average success, Dec 8": ("s3m_acc_os_s1", lambda r: (r["acc"], 1 - .25 * r["len_frac"])),
        "diversity, all-approach count, Dec 8": ("s3m_poly_os_s1", lambda r: (r["acc"] * max(r["clusters"], 0) / 4, 1 - .25 * r["len_frac"]))}
for name, (run, sc) in arms.items():
    G = groups(run, sc); s = np.array([g[:, 1].std(ddof=1) for g in G]); tie = np.array([g[:, 0].std() == 0 for g in G]); xb = np.array([g[:, 2].mean() for g in G])
    live = s > 0
    # near-tie: own-score spread smaller than the spread the length discount alone produces
    lenonly = np.array([(g[:, 0].mean() * g[:, 3]).std(ddof=1) for g in G]); near = (~tie) & (np.array([g[:, 0].std(ddof=1) for g in G]) < 2 * lenonly)
    print(f"\n== {name}: {len(G)} groups; advantage std per group under mean-only: median {np.median(s[live]):.3f}, p10 {np.percentile(s[live], 10):.3f}, p90 {np.percentile(s[live], 90):.3f}")
    print("   share of total advantage weight           std-normalised   mean-only")
    def row(lab, m): print("   %-42s %6.1f%%        %6.1f%%   (%d groups; mean-only weight per group %.3f)" % (lab, 100 * (m & live).sum() / live.sum(), 100 * s[m].sum() / s.sum(), m.sum(), s[m].mean() if m.any() else 0))
    row("ties on own score, all fail", tie & (xb == 0)); row("ties on own score, above 0 (length only)", tie & (xb > 0)); row("near-ties (own spread < 2x length spread)", near)
    for lab, m in (("hard: agent accuracy < 0.2", xb < .2), ("medium: 0.2-0.8", (xb >= .2) & (xb < .8)), ("easy: > 0.8", xb >= .8)): row(lab, m & ~tie)
    k = ~tie; w = s[k]; print("   non-tied groups: effective share of problems carrying the gradient (sum w)^2 / (n sum w^2) = %.2f; largest-weight 25%% of problems carry %.0f%% of the weight" % (w.sum()**2 / (len(w) * (w**2).sum()), 100 * np.sort(w)[-len(w)//4:].sum() / w.sum()))
    # rare success: advantage of the one successful team in a group with a single non-zero score
    one = [g for g in G if (g[:, 1] > 0).sum() == 1]
    if one: print("   groups with exactly one scoring team (%d): its advantage is %.2f std-normalised, %.3f mean-only on average" % (len(one), np.mean([(g[:, 1].max() - g[:, 1].mean()) / g[:, 1].std(ddof=1) for g in one]), np.mean([g[:, 1].max() - g[:, 1].mean() for g in one])))
