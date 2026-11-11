"""How often does an agent restart its solution after a push? Usage: restart_rate.py PKL..."""
import pickle, sys, re
for f in sys.argv[1:]:
    d = pickle.load(open(f, "rb"))
    n = rs = 0; sends = pushes = recv = 0; agents = 0; stop = 0; dup = 0
    for r in d:
        for a, fin in zip(r["async"], r["finish"]):
            agents += 1; sends += a["n_send"]; pushes += a["n_push"]; recv += a["n_recv"]; stop += fin == "stop"
            tr = a["transcript"]
            for j in range(1, len(tr)):
                if tr[j - 1]["role"] in ("inbox", "tool") and tr[j]["role"] == "assistant":
                    prev = next((tr[k]["content"] for k in range(j - 1, -1, -1) if tr[k]["role"] == "assistant"), "")
                    cur = tr[j]["content"]
                    if len(prev) > 40 and len(cur) > 40:
                        n += 1
                        if cur[:40].strip() == prev[:40].strip() or re.sub(r"\W", "", cur[:60]) in re.sub(r"\W", "", prev):
                            rs += 1
    print(f"{f.split('/')[-1]}: agents={agents} send/agent={sends/agents:.2f} push/agent={pushes/agents:.2f} recv/agent={recv/agents:.2f} finish=stop {stop/agents:.2f} resumes={n} restarts={rs} ({rs/max(n,1):.0%})")
