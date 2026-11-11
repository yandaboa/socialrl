"""Print a few teams from a sync-comm pkl. Usage: python peek_sync.py PKL [N_PROBLEMS] [TEAM]"""
import pickle, sys
d = pickle.load(open(sys.argv[1], "rb"))
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
t = int(sys.argv[3]) if len(sys.argv) > 3 else 0
for r in d[:n]:
    N = 8
    sl = slice(t * N, (t + 1) * N)
    print(f"=== {r['set']} idx {r['idx']} gt {r['gt']} cond {r['cond']} team {t}")
    print("  problem:", r["problem"][:200].replace("\n", " "))
    print("  r1_status:", r["r1_status"][sl], "r1_lens:", r["r1_lens"][sl])
    for i, (m, txt) in enumerate(zip(r["msgs"][sl], r["r1_text"][sl])):
        print(f"  [{i + 1}] msg: {str(m)[:220]!r}" + ("" if m else f"   r1_text: {txt[:200]!r}"))
    print("  solve lens:", r["lens"][sl], "finish:", r["finish"][sl])
    for i, s in enumerate(r["texts"][sl]):
        print(f"  [{i + 1}] sol head: {s[:160]!r}  ... tail: {s[-80:]!r}")
