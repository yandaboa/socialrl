"""Print per-agent event summaries and one transcript from an async pkl. Usage: inspect_async.py PKL [problem_pos] [agent]"""
import pickle, json, sys
d = pickle.load(open(sys.argv[1], "rb"))
pp = int(sys.argv[2]) if len(sys.argv) > 2 else 0
ag = int(sys.argv[3]) if len(sys.argv) > 3 else 0
for r in d:
    print("== idx", r["idx"], "gt", r["gt"], "finish", r["finish"], "lens", r["lens"])
    for i, a in enumerate(r["async"]):
        print(f"  agent {i+1}: send={a['n_send']} recv={a['n_recv']} push={a['n_push']} check={a['n_check']} wait={a['n_wait']} bad={a['n_bad']} rounds={a['rounds']}")
        for e in a["events"]:
            if e["type"] in ("send", "bad_tool", "error"):
                print("     ", e["type"], e["t"], e.get("to"), str(e.get("text", e.get("raw", e.get("err"))))[:200].replace("\n", " "))
r = d[pp]; a = r["async"][ag]
print(f"---- transcript agent {ag+1}, problem idx {r['idx']}")
for m in a["transcript"]:
    c = m.get("content") or ""
    tc = " TOOLCALL " + json.dumps(m["tool_calls"][0]["function"])[:300] if m.get("tool_calls") else ""
    print(f"[{m['role']}]{tc} :: {c[:700]}{' ...' if len(c) > 700 else ''}\n")
