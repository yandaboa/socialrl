"""Assemble the judge benchmark.  Writes data/items.jsonl (what a judge sees) and data/gold.jsonl (reference labels).
natural:    saved teams of the base-model run, labelled twice by DeepSeek (claim_check.py, second pass with shuffled agent order).
controlled: teams built from gen_controlled.py output, truth known by construction:
  c1_same_claims_differ  four write-ups of ONE method, each announcing a different approach name      -> 1 group
  c2_same_no_claims      the same four write-ups with no announcement                                  -> 1 group
  c3_two_claims_differ   two write-ups each of TWO methods, four different announcements               -> 2 groups
  c4_two_claims_same     the same, all four announcing the SAME approach name                          -> 2 groups
Usage: python build_dataset.py SAMPLES_DIR PASS1.jsonl PASS2.jsonl CONTROLLED_RAW.jsonl"""
import json, os, random, sys
S, P1, P2, CR = sys.argv[1:5]; D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SL = {"train:0-9": "train_early", "train:40-49": "train_mid", "train:150-159": "train_final", "val:0-10": "val_early", "val:140-160": "val_final"}
p2 = {r["file"]: r for r in map(json.loads, open(P2))}; items, gold = [], []
for r in map(json.loads, open(P1)):
    d = json.load(open(os.path.join(S, r["file"]))); q = p2.get(r["file"])
    items.append(dict(id=r["file"], problem=d["problem"], responses=[(a["text"] or "")[:8200] for a in d["agents"]]))
    gold.append(dict(id=r["file"], kind="natural", slice=SL[r["spec"]], exec=[a["exec_group"] for a in r["agents"]], exec2=[a["exec_group"] for a in q["agents"]] if q else None,
                     claim=[a["claim_group"] for a in r["agents"]], work=[a.get("work") for a in r["agents"]], local=r["judge_clusters"], correct=r["correct"]))
pre = lambda lab: f"Okay, let's work on this with the team. To make sure we cover different approaches, I will use {lab.strip().strip('.').lower()}.\n\n"
for r in map(json.loads, open(CR)):
    L, A, B = r["labels"], r["A"], r["B"]; rng = random.Random(r["uid"])
    teams = [("c1_same_claims_differ", [pre(L[i]) + A[i] for i in range(4)], [1, 1, 1, 1], [1, 2, 3, 4]), ("c2_same_no_claims", A, [1, 1, 1, 1], [1, 1, 1, 1])]
    if B:
        seq = [A[0], B[0], A[1], B[1]]
        teams += [("c3_two_claims_differ", [pre(L[i]) + seq[i] for i in range(4)], [1, 2, 1, 2], [1, 2, 3, 4]), ("c4_two_claims_same", [pre(L[0]) + s for s in seq], [1, 2, 1, 2], [1, 1, 1, 1])]
    for name, resp, ex, clm in teams:
        o = rng.sample(range(4), 4); iid = f"{name}:{r['uid'][:12]}"
        items.append(dict(id=iid, problem=r["problem"], responses=[resp[i] for i in o]))
        gold.append(dict(id=iid, kind="controlled", slice=name, exec=[ex[i] for i in o], exec2=None, claim=[clm[i] for i in o], work=["real"] * 4, local=None, correct=None))
order = list(range(len(items))); random.Random(0).shuffle(order)      # mix long and short items so throughput is not order-dependent
with open(os.path.join(D, "items.jsonl"), "w") as f:
    for i in order: f.write(json.dumps(items[i]) + "\n")
with open(os.path.join(D, "gold.jsonl"), "w") as f:
    for g in gold: f.write(json.dumps(g) + "\n")
import collections; print(len(items), "items", dict(collections.Counter(g["slice"] for g in gold)))
