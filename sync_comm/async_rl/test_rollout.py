"""Rollout client check against a running policy server: 2 teams, random ids; verify ids/mask layout and decode."""
import asyncio, json, sys
sys.path.insert(0, "/root/work/sync_comm/async_rl")
from transformers import AutoTokenizer
from rl_rollout import Rollout
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B")
R = Rollout(tok, [sys.argv[1]], sys.argv[2], teams_inflight=4, seed=3)
probs = ["Find the sum of all positive divisors of 36.", "How many ordered pairs of integers (x, y) satisfy x^2 + y^2 = 25?"]
teams = asyncio.run(R.run_batch(probs, n=8, seed=5))
for tm in teams:
    print("ids", [a["agent_id"] for a in tm], "sends", [a["n_send"] for a in tm], "push", [a["n_push"] for a in tm], "fin", [a["finish"] for a in tm], "ans", [a["answer"] for a in tm], "len", [len(a["ids"]) for a in tm])
a = max(teams[0], key=lambda a: a["n_push"] + a["n_send"])
assert len(a["ids"]) == len(a["mask"])
txt = tok.decode(a["ids"][a["prompt_len"]:])
print("=== decoded response (loss tokens in [[ ]]):")
out, cur, state = [], [], None
for t, m in zip(a["ids"][a["prompt_len"]:], a["mask"][a["prompt_len"]:]):
    if m != state:
        if cur: out.append(("[[" if state else "{{") + tok.decode(cur) + ("]]" if state else "}}"))
        cur, state = [], m
    cur.append(t)
if cur: out.append(("[[" if state else "{{") + tok.decode(cur) + ("]]" if state else "}}"))
print("".join(out)[:6000])
print("=== events", json.dumps(a["events"])[:1500])
