"""Communication statistics for s3 runs (paper Appendix M style). Usage: python s3_stats.py PKL [PKL ...]"""
import json, os, pickle, sys
for f in sys.argv[1:]:
    d = pickle.load(open(f, "rb"))
    sc = {x["idx"]: x for x in json.load(open(f.replace(".pkl", ".scores.json")))} if os.path.exists(f.replace(".pkl", ".scores.json")) else None
    A = []; teams = 0; succ = 0; tok_frac = []; cent = []; recip = []; bcast = 0; direct = 0; silent = 0; nomsg_teams = 0; allow = None
    for r in d:
        n = r.get("n", 8)
        for t in range(r["teams"]):
            ags = r["s3"][t * n:(t + 1) * n]; log = r["s3_log"][t]
            A += ags; teams += 1
            names = [a["name"] for a in ags]
            if sc:
                c = sc[r["idx"]]["correct"][t * n:(t + 1) * n]; succ += any(c)
            spent = sum(a["used"] + a["final_used"] for a in ags)
            tok_frac.append(spent / (n * 4096))
            bc = sum(1 for m in log if m["to"] == "all"); bcast += bc; direct += len(log) - bc
            silent += sum(1 for a in ags if a["stats"]["n_msg"] == 0); nomsg_teams += not log
            # message graph: edge i->j if i sent >= 1 message that reached j
            edges = set()
            for m in log:
                for j in (names if m["to"] == "all" else [m["to"]]):
                    if j != m["from"]:
                        edges.add((m["from"], j))
            indeg = {j: sum(1 for (i, jj) in edges if jj == j) for j in names}
            kmax = max(indeg.values()) if indeg else 0
            cent.append(sum(kmax - k for k in indeg.values()) / (n - 1) ** 2)
            recip.append(sum(1 for (i, j) in edges if (j, i) in edges) / len(edges) if edges else 0.0)
    na = len(A); st = lambda k: sum(a["stats"][k] for a in A) / na
    print(f"== {os.path.basename(f)}: {teams} teams, n={n}")
    print(f"  msgs/agent {st('n_msg'):.2f} (broadcast share {bcast / max(1, bcast + direct):.2f}; msgs/team {(bcast + direct) / teams:.1f}; silent agents {silent / na:.2f}; silent teams {nomsg_teams / teams:.2f})")
    print(f"  reads/agent {st('n_read'):.2f}  checks/agent {st('n_check'):.2f}  notifications/agent {st('n_notif'):.2f}  idle episodes/agent {st('n_idle'):.2f}  wakes/agent {st('n_wake'):.2f}  bad tool calls/agent {st('n_bad'):.3f}")
    fin = {k: sum(a["finish"] == k for a in A) / na for k in ("stop", "idle", "spent", "error")}
    print(f"  finish: boxed-in-work {fin['stop']:.2f}  idle-at-end {fin['idle']:.2f}  allowance-spent {fin['spent']:.2f}  error {fin['error']:.2f};  answered after final request {sum(a['answer'] is not None for a in A) / na:.2f}")
    print(f"  tokens/agent {sum(a['used'] + a['final_used'] for a in A) / na:.0f}  pieces/agent {sum(a['pieces'] for a in A) / na:.1f}  allowance used {sum(tok_frac) / len(tok_frac):.2f}" + (f"  team success {succ / teams:.3f}  token efficiency {(succ / teams) / (sum(tok_frac) / len(tok_frac)):.2f}" if sc else ""))
    print(f"  message graph: centralization {sum(cent) / len(cent):.2f}  reciprocity {sum(recip) / len(recip):.2f}")
