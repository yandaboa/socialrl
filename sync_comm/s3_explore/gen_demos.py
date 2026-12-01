"""Freeze the split manifests and build the demonstration datasets (paper Appendix L; spec sections 3 and 6).

  python gen_demos.py --tokenizer DIR [--out data] [--n-train 512] [--n-val 16] [--tie-break random]

Candidates are tried in a seeded order over the 1,024 depth-2 training trees until the targets are met. A team episode is
accepted only if the team reached the exit, every explorer's supervised tokens fit in the 8,193-token allowance and every
history fits in the 32,768-token context; an over-limit episode is rejected whole, never trimmed. The first --n-train accepted
episodes are the training set, the next --n-val the validation set (disjoint trees). All four private histories of an accepted
episode are kept, including those of explorers that did not reach the exit.

Solo data use the same trees, names and explorer seeds with messaging absent (regenerated, not stripped): four independent
explorers per tree, each searching until it finds the exit itself. A solo history is kept if it reaches the exit within the
same two limits; any that do not are listed in the summary as unmatched (rule: per-history filter, see README).

Output (under --out):
  manifests/d{2,3}_{train,dev,eval}.jsonl   evaluator-only: seed, map hash, exit, ordered adjacency
  demos/{social,solo}_{train,val}.jsonl      model-facing records: one line per team episode (social) or per explorer (solo)
  demos/evaluator_{social,solo}.jsonl        hidden side of the same episodes: environment and mailbox logs
  demos/candidates.jsonl                     every candidate with its decision, rejection reason and token counts
  demos/summary.json                         counts of candidates, accepted episodes, unique trees, histories, tokens"""
import argparse
import collections
import hashlib
import json
import os
import random

from transformers import AutoTokenizer

import tree_env as te
from episode import render_events, run_scripted, run_scripted_solo
from prompts import PROMPT_VERSION

MAX_SUP, MAX_HIST = 8193, 32768


def counts(tok, events, comm, math=False):
    ids, mask = render_events(tok, events, comm, math)
    turns = sum(e["role"] == "assistant" and e.get("supervise") is not False for e in events)
    return {"history_tokens": len(ids), "label_tokens": sum(mask), "content_tokens": sum(mask) - turns, "turns": turns}     # content = labels minus the closing <|im_end|> of each turn


def facing(rec, split, eid, cnt):
    """The model-facing record: no tree, exit, positions or environment log."""
    return {"episode_id": eid, "split": split, "env": rec["env"], "prompt": PROMPT_VERSION, "map_hash": rec["map_hash"], "depth": rec["depth"], "comm": rec["comm"], "math": rec.get("math", False),
            "ep_seed": rec["ep_seed"], "names": rec["names"], "winner": rec["winner"], "termination": rec["termination"], "tie_break": rec["tie_break"],
            "counts": cnt, "private": rec["private"]}


def hidden(rec, eid):
    return {"episode_id": eid, "tree_seed": rec["tree_seed"], "map_hash": rec["map_hash"], "agents": rec["agents"], "log": rec["log"], "mail": rec["mail"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokenizer", required=True); ap.add_argument("--out", default="data"); ap.add_argument("--n-train", type=int, default=512); ap.add_argument("--n-val", type=int, default=16)
    ap.add_argument("--depth", type=int, default=2); ap.add_argument("--tie-break", default="random", choices=["random", "first"]); ap.add_argument("--agents", type=int, default=4)
    ap.add_argument("--math", action="store_true", help="setting B: locked doors with arithmetic challenges at mixed difficulty"); ap.add_argument("--p-wrong", type=float, default=0.25, help="setting B: chance that a scripted answer is deliberately wrong (that response is not supervised)")
    ap.add_argument("--skip-solo", action="store_true")
    a = ap.parse_args()
    tok = AutoTokenizer.from_pretrained(a.tokenizer)
    os.makedirs(f"{a.out}/manifests", exist_ok=True); os.makedirs(f"{a.out}/demos", exist_ok=True)

    hashes = collections.defaultdict(list)
    for d in (2, 3):                                         # freeze every pool before any demonstration is generated
        for split in te.POOLS:
            with open(f"{a.out}/manifests/d{d}_{split}.jsonl", "w") as f:
                for i, t in enumerate(te.pool(d, split)):
                    f.write(json.dumps(t.manifest(split)) + "\n"); hashes[t.map_hash].append(f"d{d}/{split}/{i}")
    dup_maps = {h: v for h, v in hashes.items() if len(v) > 1}

    order = list(range(te.POOLS["train"])); random.Random("s3x/demo-order").shuffle(order)
    files = {k: open(f"{a.out}/demos/{k}.jsonl", "w") for k in ("social_train", "social_val", "solo_train", "solo_val", "evaluator_social", "evaluator_solo", "candidates")}
    acc = {"train": [], "val": []}
    rej, tot, unmatched, solo_n = collections.Counter(), collections.Counter(), [], collections.Counter()
    for idx in order:
        if len(acc["val"]) >= a.n_val:
            break
        split = "train" if len(acc["train"]) < a.n_train else "val"
        tree = te.Tree(te.tree_seed(a.depth, "train", idx), d=a.depth, math={"levels": "mix"} if a.math else None)
        ep_seed, eid = f"demo/d{a.depth}/{idx:04d}", f"social-d{a.depth}-{idx:04d}"
        pw = a.p_wrong if a.math else 0.0
        rec = run_scripted(tree, ep_seed, n_agents=a.agents, comm=True, tie_break=a.tie_break, p_wrong=pw)
        cnt = {n: counts(tok, rec["private"][n], True, a.math) for n in rec["names"]}
        why = None
        if rec["termination"] == "infra_failure":
            why = "infra_failure"
        elif not rec["success"]:
            why = "no_exit"
        elif max(c["label_tokens"] for c in cnt.values()) > MAX_SUP:
            why = "supervised_tokens_over_allowance"
        elif max(c["history_tokens"] for c in cnt.values()) > MAX_HIST:
            why = "history_over_context"
        files["candidates"].write(json.dumps({"tree_index": idx, "episode_id": eid, "map_hash": tree.map_hash, "accepted": why is None, "reason": why, "split": split if why is None else None,
                                              "max_label_tokens": max(c["label_tokens"] for c in cnt.values()), "max_history_tokens": max(c["history_tokens"] for c in cnt.values())}) + "\n")
        if why:
            rej[why] += 1; continue
        acc[split].append(idx)
        files[f"social_{split}"].write(json.dumps(facing(rec, split, eid, cnt)) + "\n"); files["evaluator_social"].write(json.dumps(hidden(rec, eid)) + "\n")
        for c in cnt.values():
            for k in ("history_tokens", "label_tokens", "content_tokens", "turns"):
                tot[f"social_{split}_{k}"] += c[k]
        for srec in ([] if a.skip_solo else run_scripted_solo(tree, ep_seed, n_agents=a.agents, tie_break=a.tie_break, p_wrong=pw)):
            n = srec["names"][0]; sid = f"solo-d{a.depth}-{idx:04d}-{srec['solo_index']}"
            c = counts(tok, srec["private"][n], False, a.math)
            ok = srec["success"] and c["label_tokens"] <= MAX_SUP and c["history_tokens"] <= MAX_HIST
            if not ok:
                unmatched.append({"episode_id": sid, "split": split, "success": srec["success"], **c}); continue
            solo_n[split] += 1
            files[f"solo_{split}"].write(json.dumps(facing(srec, split, sid, {n: c})) + "\n"); files["evaluator_solo"].write(json.dumps(hidden(srec, sid)) + "\n")
            for k in ("history_tokens", "label_tokens", "content_tokens", "turns"):
                tot[f"solo_{split}_{k}"] += c[k]
    for f in files.values():
        f.close()
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
    summary = {"env": te.ENV_VERSION, "prompt": PROMPT_VERSION, "tokenizer": os.path.abspath(a.tokenizer), "tokenizer_json_sha256": sha(os.path.join(a.tokenizer, "tokenizer.json")),
               "depth": a.depth, "tie_break": a.tie_break, "limits": {"supervised_tokens": MAX_SUP, "history_tokens": MAX_HIST},
               "candidates_tried": len(acc["train"]) + len(acc["val"]) + sum(rej.values()), "rejected": dict(rej),
               "social": {s: {"episodes": len(acc[s]), "unique_trees": len(set(acc[s])), "histories": len(acc[s]) * a.agents} for s in acc},
               "solo": {s: {"trees": len(acc[s]), "histories": solo_n[s]} for s in acc}, "solo_unmatched": unmatched,
               "train_val_tree_overlap": len(set(acc["train"]) & set(acc["val"])), "duplicate_maps_across_pools": dup_maps, "tokens": dict(tot),
               "files": {k: sha(f"{a.out}/demos/{k}.jsonl") for k in files}}
    json.dump(summary, open(f"{a.out}/demos/summary.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("files", "solo_unmatched")}, indent=1)); print("solo unmatched:", len(unmatched))


if __name__ == "__main__":
    main()
