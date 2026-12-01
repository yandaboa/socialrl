"""Tokenised demonstration histories, label masks and packing for the SFT stage (spec section 7).

One training example = one explorer's private history, rendered to the exact token sequence the policy sees at inference
(episode.History). labels[i] = ids[i] where the explorer itself produced the token (its reasoning, its tool calls, and the
<|im_end|> that closes each of its turns) and -100 everywhere else: system prompt, tool schemas, the task turn, observations,
tool acknowledgements, notifications, inbox contents and chat headers. The same words are therefore supervised in the sender's
history (inside its message call) and ignored in the recipient's (inside a read_messages result).

Packing: a "packed sequence" is a set of complete histories whose lengths sum to at most max_tokens (32,768). Histories in a pack
are isolated from each other: no attention across them, positions restart at 0 for each, and no label crosses a boundary. The
trainer gets exactly that by running every history of a pack as its own sequence, which is the same computation as one long
sequence with block-diagonal attention and per-segment positions, without relying on any packing flag. A history is never cut
to fill a pack; leftover room is padding."""
import json
import random

from episode import render_events


def load_histories(path, tok, limit=None):
    """Render every private history in a demos/*.jsonl file. Checks the token counts against those recorded at generation."""
    out = []
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            for n in r["names"]:
                ids, mask = render_events(tok, r["private"][n], r["comm"], r.get("math", False))
                c = r["counts"][n]
                assert len(ids) == c["history_tokens"] and sum(mask) == c["label_tokens"], f"{r['episode_id']} {n}: token counts differ from generation (tokenizer or renderer changed)"
                out.append({"episode_id": r["episode_id"], "name": n, "ids": ids, "mask": mask, "n": len(ids), "n_sup": sum(mask)})
            if limit and len(out) >= limit:
                break
    return out


def labels_of(h):
    return [t if m else -100 for t, m in zip(h["ids"], h["mask"])]


def make_packs(hists, n_packs, max_tokens=32768, seed=0, window=48):
    """n_packs packs of history indices. Histories are taken in a seeded shuffled order (reshuffled when exhausted); a pack takes the
    next history and then, among the next `window` waiting ones, every history that still fits. Returns [[idx, ...], ...]."""
    rng, queue, packs, epoch = random.Random(f"{seed}|pack"), [], [], 0
    assert max(h["n"] for h in hists) <= max_tokens

    def refill():
        nonlocal epoch
        o = list(range(len(hists))); rng.shuffle(o); queue.extend(o); epoch += 1

    while len(packs) < n_packs:
        if len(queue) < window + 1:
            refill()
        pack, used = [queue.pop(0)], 0
        used = hists[pack[0]]["n"]
        i = 0
        while i < min(window, len(queue)):
            if used + hists[queue[i]]["n"] <= max_tokens and queue[i] not in pack:
                used += hists[queue[i]]["n"]; pack.append(queue.pop(i))
            else:
                i += 1
        packs.append(pack)
    return packs, epoch


def pack_stats(hists, pack, max_tokens=32768):
    n = sum(hists[i]["n"] for i in pack)
    return {"histories": len(pack), "tokens": n, "occupancy": n / max_tokens, "supervised": sum(hists[i]["n_sup"] for i in pack)}
