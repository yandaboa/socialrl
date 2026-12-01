"""Evaluator-side metrics of one episode record (uses the hidden tree; nothing here is shown to a policy).

Coordination is measured by what explorers did with information they had READ, not by message counts:
  claims / reports     messages matching the two demonstration templates
  dup_claim            a claim for a branch a teammate had already claimed (by send order) and not yet reported exhausted
  claim_followed       the claimer's next move from that fork goes into the claimed door
  entries              first moves of an explorer from a fork into one of its doors
  informed entries     entries made after the explorer had read at least one teammate's claim at that fork
  avoided              informed entries into a door none of those read claims named (the explorer went elsewhere)
  false_report         a reported branch that contains the exit; full_inspection: the sender had stood in every room of it
  retreat_after_report an explorer inside a branch when it read a report of that branch, whose next move goes back toward the entry
  room_overlap         (V - U) / V, V = sum_i (|R_i| - 1), U = |union R_i| - 1 (Appendix M); shared corridors count
  leaf_overlap         same, over dead ends only: repeated terminal work without the unavoidable shared corridors"""
import collections
import math

from expert import CLAIM_RE, REPORT_RE
from tree_env import Tree


def _rooms_below(tree, fork, door):
    out, stack = [], [door]
    while stack:
        r = stack.pop(); out.append(r)
        stack += [x for x in tree.doors[r] if x != tree.parent[r] and x != fork]
    return out


def episode_metrics(rec, tree=None, allowance=8192):
    tree = tree or Tree(rec["tree_seed"], d=rec["depth"])
    names, N = rec["names"], len(rec["names"])
    forks = set(tree.forks) | {tree.start}
    m = {"success": float(rec["success"]), "termination": rec["termination"], "n_agents": N}
    ag = rec["agents"]
    toks = [ag[n].get("gen_tokens", 0) for n in names]
    m["tokens_team"] = sum(toks)
    m["moves_team"] = sum(ag[n]["moves"] for n in names)
    calls = [e for e in rec["log"]]
    m["tool_calls"] = len(calls)
    m["invalid_calls"] = sum(not e["ok"] for e in calls)
    m["invalid_rate"] = m["invalid_calls"] / max(1, len(calls))
    for tname in ("move", "look", "message", "read_messages", "check_notifications"):
        m["n_" + tname] = sum(e["tool"] == tname for e in calls)
    R = {n: set(ag[n]["visited"]) for n in names}
    V, U = sum(len(R[n]) - 1 for n in names), len(set().union(*R.values())) - 1
    m["unique_rooms"], m["room_overlap"] = U, ((V - U) / V if V else 0.0)
    leaves = set(tree.leaves)
    Lv, Lu = sum(len(R[n] & leaves) for n in names), len(set().union(*R.values()) & leaves)
    m["unique_leaves"], m["leaf_overlap"] = Lu, ((Lv - Lu) / Lv if Lv else 0.0)
    m["agents_idle"] = sum(ag[n]["state"] == "idle" for n in names)
    m["agents_exited"] = len(rec.get("exited", {})); m["distinct_exits"] = len(set(rec.get("exited", {}).values()))
    m["n_submit"] = sum(e["tool"] == "submit_answer" for e in rec["log"])
    if tree.family:                                   # setting B: which arithmetic family each explorer chose, got through, and how its answers went
        m["fam_exited"] = [tree.family_of(rec["exited"][n]) if n in rec.get("exited", {}) else None for n in names]
        m["fam_solved"] = [f for n in names for f in ag[n].get("solved", [])]; m["fam_wrong"] = [f for n in names for f in ag[n].get("wrong", [])]
        m["families_exited"] = len({f for f in m["fam_exited"] if f})
    m["agents_out_of_budget"] = sum(ag[n]["state"] in ("finished_budget", "finished_context") for n in names)
    m["progress"] = max(max((tree.depth[r] for r in R[n] if r in tree.path_to(tree.exit)), default=0) for n in names) / tree.shortest

    # first fork: which listed forward door each explorer first entered
    first, start_fwd = {}, list(tree.doors[tree.start])
    for e in calls:
        if e["tool"] == "move" and e["ok"] and e["room"] == tree.start and e["agent"] not in first:
            first[e["agent"]] = start_fwd.index(e["to_room"])
    m["first_doors"] = [first.get(n, -1) for n in names]
    m["first_unique"] = len(set(first.values()))
    m["exit_first_door"] = tree.exit_door_index()[0]
    if tree.family:
        m["fam_first"] = [tree.family[start_fwd[d]] if d >= 0 else None for d in m["first_doors"]]
        m["families_first"] = len({f for f in m["fam_first"] if f})
    m["exit_door_covered"] = float(m["exit_first_door"] in first.values())

    # messages
    sends = [e for e in rec["mail"] if e["ev"] == "send"]
    read_ids = {i for e in rec["mail"] if e["ev"] == "read" for i in e["ids"]}
    deliveries = collections.Counter(e["id"] for e in rec["mail"] if e["ev"] == "deliver")
    read_pairs = sum(len(e["ids"]) for e in rec["mail"] if e["ev"] == "read")
    m["messages"] = len(sends)
    m["broadcast_share"] = sum(e["to"] == "all" for e in sends) / len(sends) if sends else float("nan")
    m["read_share"] = read_pairs / sum(deliveries.values()) if deliveries else float("nan")       # delivered copies that were read
    m["senders"] = len({e["from"] for e in sends})
    m["msg_chars"] = sum(len(e["text"]) for e in sends) / len(sends) if sends else float("nan")
    by_id = {e["id"]: e for e in sends}
    send_t = {e["id"]: e["t"] for e in sends}

    # walk the log in order, tracking what each explorer has read and where it is
    read_claims = {n: collections.defaultdict(dict) for n in names}       # reader -> fork -> {sender: door}
    live_claims = collections.defaultdict(dict)                            # fork -> {sender: door} (sent, not superseded/exhausted)
    pending = {}                                                           # sender -> (fork, door) of its last claim not yet acted on
    seen_rooms = {n: {tree.start} for n in names}
    entered = {n: set() for n in names}
    k = collections.Counter()
    path = {n: [tree.start] for n in names}
    watch = {}                                                             # reader -> fork it should retreat toward after reading a report
    template = 0
    for e in calls:
        n = e["agent"]
        if e["tool"] == "move" and e["ok"]:
            fr, to = e["room"], e["to_room"]
            if n in watch:
                k["retreat_opportunity"] += 1; k["retreat_after_report"] += (to == tree.parent[fr]); watch.pop(n)
            if fr in forks and to != tree.parent[fr]:
                if n in pending and pending[n][0] == fr:
                    k["claims_acted"] += 1; k["claim_followed"] += (pending[n][1] == to); pending.pop(n)
                if (fr, to) not in entered[n]:
                    entered[n].add((fr, to)); k["entries"] += 1
                    rc = read_claims[n].get(fr, {})
                    if rc:
                        k["informed_entries"] += 1; k["avoided"] += (to not in rc.values())
                    k["dup_entry"] += any((fr, to) in entered[x] for x in names if x != n)
            seen_rooms[n].add(to)
            if len(path[n]) > 1 and to == path[n][-2]:
                path[n].pop()
            else:
                path[n].append(to)
        elif e["tool"] == "message" and e["ok"]:
            text = e["args"]["text"]
            cl, rp = CLAIM_RE.findall(text), REPORT_RE.findall(text)
            template += bool(cl or rp)
            for f, d in rp:
                k["reports"] += 1
                if f in tree.doors and d in tree.doors[f]:
                    false = tree.subtree_has_exit(f, d)
                    below = _rooms_below(tree, f, d) if d != tree.parent[f] else []
                    full = bool(below) and all(r in seen_rooms[n] for r in below)
                    k["false_reports"] += false; k["full_inspection_reports"] += full; k["false_full_reports"] += (false and full)
                else:
                    k["malformed_reports"] += 1
                live_claims[f] = {s: x for s, x in live_claims[f].items() if x != d}
            for f, d in cl:
                k["claims"] += 1
                k["dup_claims"] += any(x == d for s, x in live_claims[f].items() if s != n)
                live_claims[f][n] = d; pending[n] = (f, d)
        elif e["tool"] == "read_messages":
            for i in e.get("read_ids", []):
                s = by_id[i]
                for f, d in CLAIM_RE.findall(s["text"]):
                    read_claims[n][f][s["from"]] = d
                for f, d in REPORT_RE.findall(s["text"]):
                    read_claims[n][f] = {a: x for a, x in read_claims[n][f].items() if x != d}
                    p = path[n]
                    if f in p[:-1] and p[p.index(f) + 1] == d:
                        watch[n] = f
    for key in ("claims", "dup_claims", "claims_acted", "claim_followed", "entries", "informed_entries", "avoided", "dup_entry", "reports", "false_reports",
                "full_inspection_reports", "false_full_reports", "malformed_reports", "retreat_opportunity", "retreat_after_report"):
        m[key] = k[key]
    m["template_share"] = template / len(sends) if sends else float("nan")
    # delay from a message's arrival to the recipient reading it, in environment events
    delays = [e["t"] - send_t[i] for e in rec["mail"] if e["ev"] == "read" for i in e["ids"]]
    m["read_delay_events"] = sum(delays) / len(delays) if delays else float("nan")
    m["efficiency"] = m["success"] * N * allowance / m["tokens_team"] if m["tokens_team"] else float("nan")
    return m


RATIOS = {"dup_claim_rate": ("dup_claims", "claims"), "claim_followed_rate": ("claim_followed", "claims_acted"), "informed_entry_share": ("informed_entries", "entries"),
          "avoid_rate": ("avoided", "informed_entries"), "dup_entry_rate": ("dup_entry", "entries"), "false_report_rate": ("false_reports", "reports"),
          "retreat_rate": ("retreat_after_report", "retreat_opportunity"), "invalid_rate": ("invalid_calls", "tool_calls")}
MEANS = ("success", "tokens_team", "moves_team", "unique_rooms", "room_overlap", "unique_leaves", "leaf_overlap", "first_unique", "exit_door_covered", "messages", "claims",
         "reports", "n_read_messages", "n_look", "agents_idle", "agents_out_of_budget", "progress", "agents_exited", "distinct_exits", "n_submit", "broadcast_share", "read_share", "template_share", "msg_chars", "read_delay_events")


def aggregate(ms, allowance=8192):
    """Pooled summary of a list of episode metrics: means of per-episode values, ratios of pooled counts."""
    out = {"episodes": len(ms)}
    for key in MEANS:
        xs = [m[key] for m in ms if not (isinstance(m[key], float) and math.isnan(m[key]))]
        out[key] = sum(xs) / len(xs) if xs else float("nan")
    for key, (a, b) in RATIOS.items():
        den = sum(m[b] for m in ms)
        out[key] = sum(m[a] for m in ms) / den if den else float("nan")
    N = ms[0]["n_agents"] if ms else 0
    out["efficiency"] = out["success"] * N * allowance / out["tokens_team"] if ms and out["tokens_team"] else float("nan")      # SR * N * L / mean team tokens (Appendix M)
    fd = collections.Counter(d for m in ms for d in m["first_doors"] if d >= 0)
    tot = sum(fd.values())
    out["first_door_share"] = [fd[i] / tot if tot else float("nan") for i in range(3)]
    if ms and "fam_first" in ms[0]:
        ff = collections.Counter(f for m in ms for f in m["fam_first"] if f); fx = collections.Counter(f for m in ms for f in m["fam_exited"] if f)
        so = collections.Counter(f for m in ms for f in m["fam_solved"]); wr = collections.Counter(f for m in ms for f in m["fam_wrong"])
        n_ag = sum(len(m["fam_first"]) for m in ms)
        out["family"] = {f: {"first_share": ff[f] / max(1, sum(ff.values())), "exited_share": fx[f] / max(1, n_ag), "answers": so[f] + wr[f], "answer_acc": so[f] / (so[f] + wr[f]) if so[f] + wr[f] else float("nan")} for f in ("add", "mul", "mod")}
        out["families_first"] = sum(m["families_first"] for m in ms) / len(ms); out["families_exited"] = sum(m["families_exited"] for m in ms) / len(ms)
    return out


def mean_se(xs):
    xs = [x for x in xs if not math.isnan(x)]
    if not xs:
        return float("nan"), float("nan")
    mu = sum(xs) / len(xs)
    return mu, (math.sqrt(sum((x - mu) ** 2 for x in xs) / (len(xs) - 1) / len(xs)) if len(xs) > 1 else float("nan"))
