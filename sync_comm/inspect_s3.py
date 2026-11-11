"""Print the message log and the transcripts of agents that messaged or read in an s3 pkl. Usage: inspect_s3.py PKL [max_agents]"""
import pickle, sys
d = pickle.load(open(sys.argv[1], "rb")); k = int(sys.argv[2]) if len(sys.argv) > 2 else 2
shown = 0
for r in d:
    n = r.get("n", 8)
    for t in range(r["teams"]):
        log = r["s3_log"][t]
        if not log: continue
        print(f"== idx {r['idx']} team {t} gt={r['gt']} answers={[a['answer'] for a in r['s3'][t*n:(t+1)*n]]}")
        for m in log: print(f"   t={m['t']:4d} {m['from']} -> {m['to']}: {m['text'][:300]!r}")
        for a in r["s3"][t*n:(t+1)*n]:
            if (a["stats"]["n_msg"] or a["stats"]["n_read"]) and shown < k:
                shown += 1; print(f"--- transcript {a['name']} ({a['finish']}, used {a['used']}):")
                for m in a["transcript"]:
                    print(f"   [{m['role']}] {m['content'][:600]!r}")
