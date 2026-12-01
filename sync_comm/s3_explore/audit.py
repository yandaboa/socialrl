"""Audit the demonstration datasets before training (spec sections 6, 7, 9).  python audit.py --tokenizer DIR [--data data]

Writes DATA/demos/AUDIT.md with
  * counts: candidates, accepted episodes, unique trees, histories, tokens; rejection reasons; solo histories without a match
  * what the scripted teams do, measured with the same metrics as the model evaluation (claims, duplicate claims, reads before
    committing to a branch, false reports, room overlap, first-door spread), for the team and the solo data
  * a label check over every history: supervised text == the explorer's own responses, nothing received is supervised
  * one complete sender / recipient pair with supervised tokens marked, so the same words can be seen with and without loss"""
import argparse
import collections
import json
import os

from transformers import AutoTokenizer

from episode import render_events
from metrics import aggregate, episode_metrics
from tree_env import Tree


def marked(tok, ids, mask, lo=0, hi=None):
    """Text of ids[lo:hi] with supervised spans wrapped in [[ ]]."""
    out, on = [], False
    for t, m in list(zip(ids, mask))[lo:hi]:
        if m and not on:
            out.append("[["); on = True
        if not m and on:
            out.append("]]"); on = False
        out.append(tok.decode([t]))
    return "".join(out) + ("]]" if on else "")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tokenizer", required=True); ap.add_argument("--data", default="data")
    a = ap.parse_args()
    tok = AutoTokenizer.from_pretrained(a.tokenizer)
    D = os.path.join(a.data, "demos")
    S = json.load(open(os.path.join(D, "summary.json")))
    L = ["# Demonstration data audit", "", f"Environment `{S['env']}`, prompts `{S['prompt']}`, tokenizer.json sha256 `{S['tokenizer_json_sha256']}`, depth {S['depth']}, tie-break `{S['tie_break']}`.", "",
         "## Counts", "", f"- Candidates tried: {S['candidates_tried']}; rejected: {S['rejected'] or 'none'}.",
         f"- Train / validation tree overlap: {S['train_val_tree_overlap']}; identical maps across all pools: {len(S['duplicate_maps_across_pools'])}.", "",
         "| Set | Episodes | Unique trees | Histories | History tokens | Supervised tokens (labels) | Of which closing `<|im_end|>` | Responses |", "|---|---|---|---|---|---|---|---|"]
    T = S["tokens"]
    for kind in ("social", "solo"):
        for split in ("train", "val"):
            k = f"{kind}_{split}"
            ep = S["social"][split]["episodes"] if kind == "social" else S["solo"][split]["histories"]
            tr = S["social"][split]["unique_trees"] if kind == "social" else S["solo"][split]["trees"]
            hs = S["social"][split]["histories"] if kind == "social" else S["solo"][split]["histories"]
            L.append(f"| {kind} {split} | {ep} | {tr} | {hs} | {T[k + '_history_tokens']:,} | {T[k + '_label_tokens']:,} | {T[k + '_label_tokens'] - T[k + '_content_tokens']:,} | {T[k + '_turns']:,} |")
    L += ["", f"A solo episode is one explorer. Solo histories dropped by the per-history filter (no match for a team history): {len(S['solo_unmatched'])}.",
          f"50 updates x 8 packs x 32,768 tokens = 13.1M context tokens: {13107200 / T['social_train_history_tokens']:.2f} passes over the team data, {13107200 / T['solo_train_history_tokens']:.2f} over the solo data.", ""]

    # behaviour of the scripted explorers
    hid = {json.loads(l)["episode_id"]: json.loads(l) for l in open(os.path.join(D, "evaluator_social.jsonl"))}
    ms, lens, sups, bad = [], [], [], 0
    pair = None
    for split in ("train", "val"):
        for line in open(os.path.join(D, f"social_{split}.jsonl")):
            r = json.loads(line); h = hid[r["episode_id"]]
            rec = {**r, **h, "success": True, "tree_seed": h["tree_seed"]}
            for n in r["names"]:
                rec["agents"][n]["gen_tokens"] = r["counts"][n]["label_tokens"]
            tree = Tree(h["tree_seed"], d=r["depth"])
            ms.append(episode_metrics(rec, tree))
            for n in r["names"]:
                ids, mask = render_events(tok, r["private"][n], True)
                lens.append(len(ids)); sups.append(sum(mask))
                own = "".join(e["text"] + "<|im_end|>" for e in r["private"][n] if e["role"] == "assistant")
                bad += "".join(tok.decode([t]) for t, m in zip(ids, mask) if m) != own
            if pair is None and split == "val":
                pair = (r, h)
    A = aggregate(ms)
    solo_moves, solo_first = [], collections.Counter()
    for line in open(os.path.join(D, "evaluator_solo.jsonl")):
        h = json.loads(line); n = next(iter(h["agents"]))
        solo_moves.append(h["agents"][n]["moves"])
        t = Tree(h["tree_seed"], d=S["depth"])
        solo_first[list(t.doors[t.start]).index(next(e["to_room"] for e in h["log"] if e["tool"] == "move"))] += 1
    tot = sum(solo_first.values())
    L += ["## What the scripted explorers do", "", f"Team episodes ({A['episodes']}): every one reaches the exit (a condition of acceptance).", "",
          "| Measure | Scripted teams | Paper, where it reports one |", "|---|---|---|",
          f"| Moves per team | {A['moves_team']:.0f} | |", f"| Supervised tokens per team | {A['tokens_team']:.0f} | |",
          f"| Messages per team (all broadcasts, all in the two templates) | {A['messages']:.1f} ({A['claims']:.1f} claims, {A['reports']:.1f} reports) | |",
          f"| Messages per 100 moves | {100 * A['messages'] / A['moves_team']:.1f} | 9.8 (fine-tuned teams, depth 3) |",
          f"| Delivered messages that were read | {A['read_share']:.0%} | 98% |",
          f"| Claims that duplicate a teammate's live claim | {A['dup_claim_rate']:.0%} | 40% of the first four, 14% of later ones |",
          f"| Claimer enters the branch it claimed | {A['claim_followed_rate']:.0%} | 98% |",
          f"| Branch entries made after reading a teammate's claim at that fork | {A['informed_entry_share']:.0%} | |",
          f"| ... of those, entries into a door no read claim named | {A['avoid_rate']:.0%} | 58% (chose a different door after reading a claim) |",
          f"| False exhaustion reports | {A['false_report_rate']:.0%} | 0% when the sender saw the whole branch |",
          f"| Backs out after reading a report of the branch it is in | {A['retreat_rate']:.0%} | |",
          f"| Room overlap (Appendix M) | {A['room_overlap']:.3f} | |", f"| Dead ends visited by more than one explorer | {A['leaf_overlap']:.3f} | |",
          f"| Distinct first-fork doors entered per team | {A['first_unique']:.2f} | |",
          f"| First move by listed door position | {' / '.join(f'{x:.0%}' for x in A['first_door_share'])} | |", "",
          f"Solo explorers ({len(solo_moves)}): median {sorted(solo_moves)[len(solo_moves) // 2]} moves, maximum {max(solo_moves)}; first move by listed door position "
          f"{' / '.join(f'{solo_first[i] / tot:.0%}' for i in range(3))} (paper: 36% / 32% / 32% for solo-trained agents).", "",
          "## Label check", "", f"- Histories checked: {len(lens)}; histories whose supervised text differs from the explorer's own responses: {bad}.",
          f"- History length: median {sorted(lens)[len(lens) // 2]:,}, maximum {max(lens):,} tokens (limit 32,768). Supervised tokens per history: median {sorted(sups)[len(sups) // 2]:,}, maximum {max(sups):,} (limit 8,193).", ""]

    # one sender / recipient pair
    r, h = pair
    snd = next(e for e in h["log"] if e["tool"] == "message")
    text, sender = snd["args"]["text"], snd["agent"]
    rcv = next(n for n in r["names"] if n != sender)
    L += ["## One sender / recipient pair", "", f"Episode `{r['episode_id']}`. `[[ ]]` marks supervised tokens. {sender} sends \"{text}\"; {rcv} later reads it.", ""]
    for who, title in ((sender, "Sender"), (rcv, "Recipient")):
        ids, mask = render_events(tok, r["private"][who], True)
        s_all = tok.decode(ids, skip_special_tokens=False)
        start = s_all.index("<|im_start|>user")
        lo = len(tok.encode(s_all[:start], add_special_tokens=False))
        need = text if who == sender else f'"from": "{sender}", "text": "{text}'
        hi = lo
        acc = ""
        for j in range(lo, len(ids)):
            acc += tok.decode([ids[j]])
            if need in acc and acc.rstrip().endswith("<|im_start|>assistant"):
                hi = j + 1; break
        L += [f"### {title}: {who} (history of {len(ids):,} tokens, {sum(mask):,} supervised; shown from the first user turn to just after the message)", "", "```", marked(tok, ids, mask, lo, hi or None), "```", ""]
    full = os.path.join(D, "audit_pair_full.txt")
    with open(full, "w") as f:
        for who in (sender, rcv):
            ids, mask = render_events(tok, r["private"][who], True)
            f.write(f"===== {who} =====\n{marked(tok, ids, mask)}\n\n")
    L += [f"The two complete histories, marked the same way, are in `{os.path.basename(full)}`.", ""]
    open(os.path.join(D, "AUDIT.md"), "w").write("\n".join(L))
    print("\n".join(L[:60]))


if __name__ == "__main__":
    main()
