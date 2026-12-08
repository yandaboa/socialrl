"""Protocol metrics for math team episodes (gen_teams.py rows): does a team claim, read, resolve overlaps, report?

  python metrics.py runs/x/teams.jsonl [--judge-url http://h:p/v1 --judge-model judge] [--out runs/x/metrics.json]

Rule-based, per agent (from its own transcript and events, nothing privileged):
  claim_first     its first tool call is a CLAIM to all, sent within CLAIM_TOKENS generated tokens (before solving)
  notif_followed  share of unread-message notifications whose next tool call is read_messages (an unread notification
                  still pending when the agent finishes counts as not followed)
  report_answer   it sent a REPORT with an answer; report_true: that answer is the one it submitted
  own_finish      it ended with its own boxed answer (not through the final-answer request)
  template_share  share of its messages that are CLAIM / REPORT
  leak            its own text or messages use words only the generation prompt could have supplied
  protocol_ok     claim_first, every notification followed, a true answer report, own_finish, only template messages,
                  no invalid tool call, no leak                                     (the per-history BC filter, with correctness)
Claim groups (which claims name the same method) come from the judge when --judge-url is given, else from a lexical match of
the method names; with them, per team:
  first_distinct / final_distinct   distinct methods among the agents' first / last claims
  dup_seen, dup_resolved            pairs (i < j by agent number) whose first claims name the same method and where j read
                                    i's claim; resolved = j's last claim names a method no lower-numbered teammate holds
  wrong_switch                      an agent changed method without a dead-end report although it had the smallest number
                                    among the agents on its first method
  claim_followed                    (judge) share of agents whose work carries out the method they claimed last
  keep                              protocol_ok, no unresolved duplicate it had read, no wrong switch, claim followed"""
import argparse, asyncio, json, os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.dirname(HERE)
for p in (HERE, SYNC, os.path.join(SYNC, "async_rl")):
    if p not in sys.path:
        sys.path.insert(0, p)
from protocol import parse_message, LEAK_RE  # noqa: E402
from gen_async import parse_tool_call  # noqa: E402
from gen_s3 import parse_to  # noqa: E402

CLAIM_TOKENS = 400


def norm_ans(s):
    s = re.sub(r"\\boxed\{(.*)\}", r"\1", s or "", flags=re.S)
    s = re.sub(r"\\(text|mathrm|mathbf|left|right|,|;|!|displaystyle|dfrac|tfrac)", lambda m: "\\frac" if m.group(1) in ("dfrac", "tfrac") else "", s)
    return re.sub(r"[\s$.{}]+", "", s).lower()


def agent_metrics(a, names):
    me = a["agent_id"]
    msgs, calls, notif_total, notif_followed, pending = [], [], 0, 0, False
    for e in a["transcript"]:
        if e["role"] == "tool_call":
            pc = parse_tool_call(e["content"]); name = pc[0] if pc else None
            calls.append(name)
            if pending:
                notif_total += 1; notif_followed += int(name == "read_messages"); pending = False
            if name == "read_messages":
                pending = False
        elif e["role"] in ("tool", "notification"):
            if '"notice": "You have' in e["content"]:
                pending = True
    if pending:
        notif_total += 1
    sends = [e for e in a["events"] if e["type"] == "send"]
    for e in sends:
        msgs.append({"t": e["t"], "to": e["to"], "text": e["text"], "p": parse_message(e["text"])})
    claims = [m for m in msgs if m["p"][0] == "claim"]; reports = [m for m in msgs if m["p"][0] == "report"]
    own = "\n".join(e["content"] for e in a["transcript"] if e["role"] == "assistant") + "\n" + "\n".join(m["text"] for m in msgs)
    first_is_claim = bool(calls) and calls[0] == "message" and bool(msgs) and msgs[0]["p"][0] == "claim" and msgs[0]["to"] == "all"
    ans_reports = [m for m in reports if m["p"][2] == "answer"]
    last_rep = ans_reports[-1] if ans_reports else None
    fa = norm_ans(a["answer"]) if a["answer"] else ""
    rep_true = bool(last_rep and fa and (fa in norm_ans(last_rep["p"][3]) or norm_ans(last_rep["p"][3]) in fa))
    reads = [e for e in a["events"] if e["type"] == "read"]
    m = {"agent_id": me, "num": int(me.split("_")[1]), "correct": a["correct"], "gen_tokens": a["gen_tokens"], "finish": a["finish"],
         "n_msgs": len(msgs), "n_claims": len(claims), "n_reports": len(reports), "n_reads": len(reads), "n_bad": a["n_bad"],
         "claim_first": int(first_is_claim and msgs[0]["t"] <= CLAIM_TOKENS), "t_first_claim": claims[0]["t"] if claims else None,
         "notif_total": notif_total, "notif_followed": notif_followed,
         "report_answer": int(bool(last_rep)), "report_true": int(rep_true), "report_dead": sum(r["p"][2] == "dead end" for r in reports),
         "own_finish": int(a["finish"] == "stop"), "template_share": (len(claims) + len(reports)) / len(msgs) if msgs else 0.0,
         "leak": int(bool(LEAK_RE.search(own))), "boxed_in_msg": int(any("\\boxed" in x["text"] for x in msgs)),
         "claims": [{"t": c["t"], "method": c["p"][1], "idea": c["p"][2]} for c in claims],
         "read_from": sorted({f for e in reads for f in e["from"]}),
         "decisions": dict(Counter(e["kind"] for e in a["events"] if e["type"] == "decide")),
         "dead_before_switch": int(len(claims) > 1 and any(r["p"][2] == "dead end" and r["t"] <= claims[-1]["t"] for r in reports))}
    m["protocol_ok"] = int(m["claim_first"] and notif_followed == notif_total and m["report_true"] and m["own_finish"] and m["template_share"] == 1.0
                           and a["n_bad"] == 0 and not m["leak"] and a["finish"] != "error")
    return m


def lex_key(method):
    w = [x for x in re.findall(r"[a-z]+", method.lower()) if x not in ("the", "a", "an", "of", "and", "by", "with", "method", "approach", "using", "via", "direct", "to", "for", "in", "on")]
    return " ".join(sorted(set(w[:4])))


def lex_groups(claims):
    keys = {}
    return [keys.setdefault(lex_key(c["method"]), len(keys)) for c in claims]


JUDGE_SYS = ("You are given short method claims that agents made for the same math problem. Decide which claims describe the SAME solution "
             "method. Two claims are the same method when they would lead to essentially the same main steps, even if they are named or "
             "worded differently; they are different methods only when the key idea differs (for example coordinates versus synthetic "
             "geometry, direct counting versus complementary counting, algebraic manipulation versus substitution of specific values). "
             "When in doubt, say they are the same. Give every claim a group number; claims with the same number are the same method.")


async def judge_groups(client, sem, model, problem, claims):
    if len(claims) <= 1:
        return [0] * len(claims)
    lines = "\n".join(f"{i + 1}. {c['method']} | {c['idea']}" for i, c in enumerate(claims))
    item = {"type": "integer"}
    schema = {"type": "object", "properties": {str(i + 1): item for i in range(len(claims))}, "required": [str(i + 1) for i in range(len(claims))]}
    async with sem:
        for attempt in range(3):
            try:
                r = await client.chat.completions.create(model=model, temperature=0.0 if attempt == 0 else 0.5, max_tokens=256,
                                                         messages=[{"role": "user", "content": f"{JUDGE_SYS}\n\nProblem:\n{problem[:3000]}\n\nClaims:\n{lines}"}],
                                                         response_format={"type": "json_schema", "json_schema": {"name": "groups", "schema": schema}},
                                                         extra_body={"chat_template_kwargs": {"enable_thinking": False}})
                d = json.loads(r.choices[0].message.content)
                return [int(d[str(i + 1)]) for i in range(len(claims))]
            except Exception:
                await asyncio.sleep(1 + attempt)
    return None


FOLLOW_SYS = ("An agent announced which method it would use on a math problem and then wrote a solution. Decide whether the solution "
              "actually uses the announced method as its main line of attack. Answer true if the main steps are an instance of the "
              "announced method (a loose match is enough). Answer false if the solution takes a clearly different route, or does no real "
              "mathematical work.")


async def judge_follows(client, sem, model, problem, claim, solution):
    schema = {"type": "object", "properties": {"follows": {"type": "boolean"}}, "required": ["follows"]}       # no free-text field: a long reason used to cut the JSON off
    async with sem:
        for attempt in range(3):
            try:
                r = await client.chat.completions.create(model=model, temperature=0.0 if attempt == 0 else 0.5, max_tokens=24,
                                                         messages=[{"role": "user", "content": f"{FOLLOW_SYS}\n\nProblem:\n{problem[:2500]}\n\nAnnounced method: {claim['method']} | {claim['idea']}\n\nSolution:\n{solution[:6000]}"}],
                                                         response_format={"type": "json_schema", "json_schema": {"name": "follows", "schema": schema}},
                                                         extra_body={"chat_template_kwargs": {"enable_thinking": False}})
                return bool(json.loads(r.choices[0].message.content)["follows"])
            except Exception:
                await asyncio.sleep(1 + attempt)
    return None


def work_after_last_claim(a):
    """the agent's own text from its last CLAIM on (what the claim-follow judge reads)"""
    out, seen = [], False
    for e in a["transcript"]:
        if e["role"] == "tool_call" and "CLAIM:" in e["content"]:
            out, seen = [], True
        elif e["role"] == "assistant" and seen and not e["content"].startswith("Read: "):
            out.append(e["content"])
    return "\n\n".join(out)


def team_metrics(row, ams, groups, src):
    """ams: agent metrics; groups: group id for every claim in the order [(agent, claim index)] of all_claims(ams)."""
    it = iter(groups)
    for m in ams:
        for c in m["claims"]:
            c["group"] = next(it)
    with_claim = [m for m in ams if m["claims"]]
    first = {m["agent_id"]: m["claims"][0]["group"] for m in with_claim}; last = {m["agent_id"]: m["claims"][-1]["group"] for m in with_claim}
    num = {m["agent_id"]: m["num"] for m in ams}
    dup_seen = dup_res = wrong = unresolved = 0
    for m in with_claim:
        me = m["agent_id"]
        lower_same_first = [o for o in first if num[o] < num[me] and first[o] == first[me]]
        seen = [o for o in lower_same_first if o in m["read_from"]]
        held_by_lower = {last[o] for o in last if num[o] < num[me]}
        if seen:
            dup_seen += 1
            dup_res += int(last[me] != first[me] and last[me] not in held_by_lower)
        m["unresolved_dup"] = int(any(last[o] == last[me] and o in m["read_from"] for o in last if num[o] < num[me]))
        unresolved += m["unresolved_dup"]
        if last[me] != first[me] and not m["dead_before_switch"] and not lower_same_first:
            wrong += 1
            m["wrong_switch"] = 1
    for m in ams:
        m.setdefault("unresolved_dup", 0); m.setdefault("wrong_switch", 0)
        # guided demonstrations applied the overlap rule with the judge's verdict at the time (their `decide` events), so they are
        # not re-judged here; free-running policies are held to the rule on the claim groups found afterwards
        m["keep"] = int(m["protocol_ok"] and m.get("follows") is not False and (bool(row.get("guided")) or (not m["unresolved_dup"] and not m["wrong_switch"])))
    n = len(ams)
    return {"id": row["id"], "team": row["team"], "group_src": src, "any_correct": int(any(m["correct"] for m in ams)), "acc": sum(m["correct"] for m in ams) / n,
            "tokens": sum(m["gen_tokens"] for m in ams) / n, "msgs": sum(m["n_msgs"] for m in ams) / n, "reads": sum(m["n_reads"] for m in ams) / n,
            "claimed": len(with_claim) / n, "first_distinct": len(set(first.values())), "final_distinct": len(set(last.values())),
            "final_distinct_correct": len({last[m["agent_id"]] for m in with_claim if m["correct"]}),
            "dup_seen": dup_seen, "dup_resolved": dup_res, "unresolved_dup": unresolved, "wrong_switch": wrong,
            "answers_distinct": len({norm_ans(a["answer"]) for a in row["agents"] if a["answer"]}),
            **{k: sum(m[k] for m in ams) / n for k in ("claim_first", "report_answer", "report_true", "own_finish", "leak", "protocol_ok", "keep", "boxed_in_msg")},
            "notif_total": sum(m["notif_total"] for m in ams), "notif_followed": sum(m["notif_followed"] for m in ams),
            "n_template": sum(m["n_claims"] + m["n_reports"] for m in ams), "n_msgs_total": sum(m["n_msgs"] for m in ams), "bad_tool": sum(m["n_bad"] for m in ams) / n,
            "switches": sum(m["n_claims"] > 1 for m in ams), "dead_reports": sum(m["report_dead"] for m in ams),
            "follows_n": sum(m.get("follows") is not None for m in ams), "follows_yes": sum(m.get("follows") is True for m in ams)}


async def analyse(rows, judge_url=None, judge_model="judge", concurrency=64, follow=True):
    all_ams = [[agent_metrics(a, r["names"]) for a in r["agents"]] for r in rows]
    claims = [[c for m in ams for c in m["claims"]] for ams in all_ams]
    groups, src = [lex_groups(c) for c in claims], "lexical"
    if judge_url:
        from openai import AsyncOpenAI
        cl = AsyncOpenAI(base_url=judge_url, api_key=os.environ.get("JUDGE_API_KEY") or "EMPTY", timeout=300); sem = asyncio.Semaphore(concurrency)
        jg = await asyncio.gather(*(judge_groups(cl, sem, judge_model, r["problem"], c) for r, c in zip(rows, claims)))
        fails = sum(g is None for g in jg)
        groups = [g if g is not None else lg for g, lg in zip(jg, groups)]; src = f"judge ({fails} fallbacks)"
        if follow:      # does each agent's work carry out the method it claimed last?
            jobs = [(m, r["problem"], a) for r, ams in zip(rows, all_ams) for m, a in zip(ams, r["agents"]) if m["claims"]]
            fl = await asyncio.gather(*(judge_follows(cl, sem, judge_model, pr, m["claims"][-1], work_after_last_claim(a)) for m, pr, a in jobs))
            for (m, _, _), f in zip(jobs, fl):
                m["follows"] = f
        await cl.close()
    return all_ams, [team_metrics(r, ams, g, src) for r, ams, g in zip(rows, all_ams, groups)]


def summarise(tms):
    n = len(tms); mean = lambda k: sum(t[k] for t in tms) / n
    nt, nf = sum(t["notif_total"] for t in tms), sum(t["notif_followed"] for t in tms)
    ds, dr = sum(t["dup_seen"] for t in tms), sum(t["dup_resolved"] for t in tms)
    return {"teams": n, "group_src": tms[0]["group_src"] if tms else None, "any_correct": mean("any_correct"), "acc": mean("acc"), "tokens_per_agent": mean("tokens"),
            "msgs_per_agent": mean("msgs"), "reads_per_agent": mean("reads"), "claimed": mean("claimed"), "claim_first": mean("claim_first"),
            "notif_followed": nf / nt if nt else None, "report_answer": mean("report_answer"), "report_true": mean("report_true"), "own_finish": mean("own_finish"),
            "template_share": sum(t["n_template"] for t in tms) / max(1, sum(t["n_msgs_total"] for t in tms)), "bad_tool": mean("bad_tool"), "leak": mean("leak"),
            "protocol_ok": mean("protocol_ok"), "keep": mean("keep"), "first_distinct": mean("first_distinct"), "final_distinct": mean("final_distinct"),
            "final_distinct_correct": mean("final_distinct_correct"), "dup_seen_pairs": ds, "dup_resolved": dr / ds if ds else None,
            "unresolved_dup_per_team": mean("unresolved_dup"), "wrong_switch_per_team": mean("wrong_switch"), "switches_per_team": mean("switches"),
            "dead_reports_per_team": mean("dead_reports"), "answers_distinct": mean("answers_distinct"), "boxed_in_msg": mean("boxed_in_msg"),
            "claim_followed": (sum(t["follows_yes"] for t in tms) / max(1, sum(t["follows_n"] for t in tms))) if any(t["follows_n"] for t in tms) else None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("teams"); ap.add_argument("--judge-url", default=""); ap.add_argument("--judge-model", default="judge"); ap.add_argument("--out", default="")
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.teams)]
    ams, tms = asyncio.run(analyse(rows, a.judge_url or None, a.judge_model))
    s = summarise(tms)
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}, indent=1))
    if a.out:
        json.dump({"summary": s, "teams": tms}, open(a.out, "w"))
