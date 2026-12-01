"""Pull representative traces out of an evaluation's episodes.jsonl (spec section 9): an explorer that reads a teammate's claim on
the door it had announced and goes elsewhere, and an explorer that reads an exhaustion report for the branch it is inside and
backs out. Prints the explorer's own history around the read (its reasoning and calls, and the tool outputs it received).

  python traces.py RES/eval/social_sft_comm_d3/episodes.jsonl [--n 1] [--success-only]"""
import argparse
import json

from expert import CLAIM_RE, REPORT_RE
from tree_env import Tree


def find(rec, tree):
    """Yield (kind, agent, index of the read among the agent's reads, details)."""
    sends = {e["id"]: e for e in rec["mail"] if e["ev"] == "send"}
    path = {n: [tree.start] for n in rec["names"]}
    mine, nread, wait = {}, {n: 0 for n in rec["names"]}, {}
    for e in rec["log"]:
        n = e["agent"]
        if e["tool"] == "move" and e["ok"]:
            fr, to = e["room"], e["to_room"]
            if n in wait:
                kind, k, info = wait.pop(n)
                if kind == "switch" and fr == info["fork"] and to != tree.parent[fr] and to != info["door"]:
                    yield kind, n, k, {**info, "entered": to}
                if kind == "retreat" and to == tree.parent[fr]:
                    yield kind, n, k, info
            if len(path[n]) > 1 and to == path[n][-2]:
                path[n].pop()
            else:
                path[n].append(to)
        elif e["tool"] == "message" and e["ok"]:
            for f, d in CLAIM_RE.findall(e["args"]["text"]):
                if n in wait and wait[n][0] == "switch" and f == wait[n][2]["fork"]:
                    continue
                mine[n] = (f, d)
        elif e["tool"] == "read_messages":
            k = nread[n]; nread[n] += 1
            for i in e.get("read_ids", []):
                s = sends[i]
                for f, d in CLAIM_RE.findall(s["text"]):
                    if mine.get(n) == (f, d) and path[n][-1] == f:
                        wait[n] = ("switch", k, {"fork": f, "door": d, "rival": s["from"]})
                for f, d in REPORT_RE.findall(s["text"]):
                    p = path[n]
                    if f in p[:-1] and p[p.index(f) + 1] == d and not tree.subtree_has_exit(f, d):
                        wait[n] = ("retreat", k, {"fork": f, "door": d, "reporter": s["from"], "depth_inside": len(p) - 1 - p.index(f)})


def window(rec, n, k, before=3, after=5):
    ev = rec["private"][n]
    reads = [i for i, e in enumerate(ev) if e["role"] == "tool" and any('"messages"' in o[:14] for o in e["outputs"])]
    i = reads[k]
    out = []
    for e in ev[max(2, i - before):i + after]:
        if e["role"] == "assistant":
            out.append(f"{n}:\n" + e["text"])
        else:
            out.append("tool output:\n" + "\n".join(e["outputs"]))
    return "\n\n".join(out)


def false_report(path):
    """The first report of a branch that contains the exit, sent from a junction below the reported fork, with the sender's own
    history around it."""
    for line in open(path):
        rec = json.loads(line); tree = Tree(rec["tree_seed"], d=rec["depth"])
        for e in rec["log"]:
            if e["tool"] != "message" or not e["ok"]:
                continue
            for f, d in REPORT_RE.findall(e["args"]["text"]):
                if f in tree.doors and d in tree.doors[f] and d != tree.parent[f] and tree.subtree_has_exit(f, d) and e["room"] in tree.forks and "I followed it" in e["args"]["text"]:
                    n, ev = e["agent"], rec["private"][e["agent"]]
                    i = next(i for i, x in enumerate(ev) if x["role"] == "assistant" and e["args"]["text"] in x.get("text", ""))
                    above = [x for x in tree.path_to(e["room"]) if x in tree.forks or x == tree.start]
                    body = "\n\n".join((f"{n}:\n" + x["text"]) if x["role"] == "assistant" else "tool output:\n" + "\n".join(x["outputs"]) for x in ev[i - 2:i + 2])
                    print(f"### A false exhaustion report\n\nEpisode {rec['ep_seed']}. {n} stands at the junction {e['room']}, {tree.depth[e['room']]} moves from the start room {tree.start}; the fork directly above it is "
                          f"{above[-2]}. It has checked the three doors of {e['room']} and reports the whole branch from the start room, which contains the exit.\n\n```\n{body}\n```\n")
                    return


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--n", type=int, default=1); ap.add_argument("--success-only", action="store_true"); ap.add_argument("--false-report", action="store_true")
    a = ap.parse_args()
    if a.false_report:
        return false_report(a.path)
    got = {"switch": 0, "retreat": 0}
    title = {"switch": "Reads a teammate's claim on its own door and takes another", "retreat": "Reads a true exhaustion report for the branch it is in and backs out"}
    for line in open(a.path):
        rec = json.loads(line)
        if a.success_only and not rec["success"]:
            continue
        tree = Tree(rec["tree_seed"], d=rec["depth"])
        for kind, n, k, info in find(rec, tree):
            if got[kind] >= a.n:
                continue
            got[kind] += 1
            print(f"### {title[kind]}\n\nEpisode {rec['ep_seed']} ({'exit found by ' + rec['winner'] if rec['success'] else 'no exit'}); {json.dumps(info)}\n\n```\n{window(rec, n, k)}\n```\n")
        if all(v >= a.n for v in got.values()):
            break


if __name__ == "__main__":
    main()
