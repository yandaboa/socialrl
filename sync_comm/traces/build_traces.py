"""Readable full team traces from saved evaluation transcripts -> team_traces.html (one self-contained page).

  python build_traces.py            # reads ../results (maze, setting B, out-of-distribution test) and ~/models/s3math_rl/logs (math)

Every team is drawn as swimlanes: one column per agent, the message board in the middle. A message is an arrow from its sender's
column to the board; a read is an arrow from the board to the reader, with the messages it returned attached. Every message on
the board lists who read it and when. An agent's column holds everything it did between its board calls.
Maze: the order of board calls is the environment's. Math has no shared clock: the order of sends is the board's own; reads are
placed by the reader's token count, moved where needed so that a read comes after the messages it returned.
Nothing is shortened. Tool-call markup and the maze's JSON observations are shown in a compact form; all other text is verbatim."""
import glob, hashlib, html, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, "..", "results"); LOGS = os.path.expanduser("~/models/s3math_rl/logs")
E = html.escape
sha = lambda s: hashlib.sha1(s.encode()).hexdigest()
FAM = {"add": "addition/subtraction", "mod": "modular arithmetic", "mul": "multiplication"}


# ---------------------------------------------------------------- swimlane renderer (shared)
def render_team(names, events, lanes, msgs, tname):
    """names: 4 agents. events: board calls in order, {kind: send|read, agent, when, mid | mids}. lanes[agent]: html of the segment
    before its first board call, then one segment per board call (what it did after that call). msgs[mid]: {frm, text, to: [..], read: {agent: when}}."""
    col = {names[0]: 1, names[1]: 2, names[2]: 4, names[3]: 5}; ci = {n: i + 1 for i, n in enumerate(names)}; END = len(events) + 3
    o = ['<div class="scroll"><div class="lanes">']
    for n in names: o.append(f'<div class="lh c{ci[n]}" style="grid-column:{col[n]}">{E(n)}</div>')
    o.append('<div class="lh lb" style="grid-column:3">Message board</div>')
    o.append(f'<div class="boardbg" style="grid-row:2 / {END}"></div>')
    for n in names:
        rows = [i + 3 for i, e in enumerate(events) if e["agent"] == n]; bounds = [2] + rows + [END]
        assert len(lanes[n]) == len(rows) + 1, (n, len(lanes[n]), len(rows))
        for k, seg in enumerate(lanes[n]):
            head = ""
            if k:
                e = events[rows[k - 1] - 3]
                if e["kind"] == "send":
                    head = f'<div class="evline"><b>{E(n)}</b> posts <span class="mid">#{e["mid"] + 1}</span></div>'
                else:
                    got = "".join(f'<div class="m"><span class="mid">#{m + 1}</span> <b class="n{ci[msgs[m]["frm"]]}">{E(msgs[m]["frm"])}</b>: {E(msgs[m]["text"])}</div>' for m in e["mids"]) or '<div class="m none">no unread messages</div>'
                    head = f'<div class="evline"><b>{E(n)}</b> reads</div><div class="env">{got}</div>'
            o.append(f'<div class="cell c{ci[n]}{" ev" if k else ""}" style="grid-column:{col[n]};grid-row:{bounds[k]} / {bounds[k + 1]}">{head}{seg}</div>')
    for i, e in enumerate(events):
        r, c = i + 3, col[e["agent"]]; left = c < 3; lo, hi = (c, 3) if left else (3, c)
        d = "r" if left == (e["kind"] == "send") else "l"
        o.append(f'<div class="wire w{ci[e["agent"]]} {e["kind"]} {d}" style="grid-row:{r};grid-column:{lo} / {hi + 1};--k:{hi - lo + 1}"></div>')
        if e["kind"] == "send":
            m = msgs[e["mid"]]
            rec = "".join(f'<span class="rc n{ci[x]}{"" if x in m["read"] else " un"}">{E(x)} {("read at " + E(str(m["read"][x]))) if x in m["read"] else "never read"}</span>' for x in m["to"])
            o.append(f'<div class="bcell" style="grid-row:{r}"><div class="card b{ci[m["frm"]]}"><div class="ch"><span class="mid">#{e["mid"] + 1}</span> <b class="n{ci[m["frm"]]}">{E(m["frm"])}</b> to all <span class="when">{E(str(e["when"]))}</span></div>'
                     f'<div class="ct">{E(m["text"])}</div><div class="rcs">{rec}</div></div></div>')
        else:
            ids = " ".join(f"#{m + 1}" for m in e["mids"]) or "nothing new"
            o.append(f'<div class="bcell {"tl" if left else "tr"}" style="grid-row:{r}"><span class="rd n{ci[e["agent"]]}">{E(ids)} to {E(e["agent"])} <span class="when">{E(str(e["when"]))}</span></span></div>')
    o.append("</div></div>")
    return "".join(o)


def tag(txt, cls=""):
    return f'<div class="tag {cls}">{E(txt)}</div>'


def notice_tag(o):
    u = o.get("unread_by_sender") or {}
    return tag("notified: " + (", ".join(f"{v} unread from {k}" for k, v in u.items()) if u else "no unread messages"), "bell")


# ---------------------------------------------------------------- maze
MAZE_RUNS = [("SFT start", "before RL", "s3_fair/evals/sft_B"), ("Normal MARL", "any-success reward, seed 1 (the seed that did not collapse)", "s3_rl_B/evals/B_team_s1"),
             ("Average success", "seed 1", "s3_mean/evals/B_mean_s1"), ("Polychromic (product)", "seed 1", "s3_fair/evals/B2_poly_s1"), ("Sum", "seed 1", "s3_fair/evals/B2_div_s1")]


def strip_call(text):
    t = re.sub(r"<tool_call>.*?(</tool_call>|$)", "", text or "", flags=re.S)
    return re.sub(r"</?think>", "", t).strip()


def obs_html(o):
    """one tool output of the maze, as readable text"""
    try: d = json.loads(o)
    except Exception: return tag(str(o), "out")
    if not isinstance(d, dict): return tag(str(o), "out")
    if "unread_by_sender" in d: return notice_tag(d)
    if "status" in d and "recipients" in d: return ""           # the send itself is drawn on the board
    if "messages" in d: return ""                                # drawn in the read envelope
    bits = []
    if d.get("error"): bits.append(f'<span class="bad">{E(d["error"])}</span>')
    if "result" in d: bits.append(f'<span class="{"ok" if d["result"] == "correct" else "bad"}">{E(str(d["result"]))}</span>')
    if "room" in d:
        s = f'in {E(d["room"])}' + (' <span class="ok">EXIT</span>' if d.get("exit") else "") + f' · doors {E(", ".join(d.get("doors") or [])) or "none"}'
        if d.get("signs"): s += " · signs: " + E("; ".join(f"{k} {v}" for k, v in d["signs"].items()))
        bits.append(s)
    if d.get("locked"): bits.append(f'locked door to {E(d["locked"]["door"])}: <b>{E(d["locked"]["challenge"])}</b> ({d["locked"].get("attempts_left")} attempts left)')
    if d.get("sealed"): bits.append("sealed: " + E(str(d["sealed"])))
    if d.get("notice"): bits.append(E(str(d["notice"])))
    rest = {k: v for k, v in d.items() if k not in ("error", "result", "room", "exit", "doors", "signs", "locked", "sealed", "notice", "arrived_from")}
    if rest: bits.append(E(json.dumps(rest)))
    return f'<div class="tag out">{" · ".join(bits)}</div>'


def maze_team(rec):
    names = rec["names"]
    sends = [e for e in rec["mail"] if e["ev"] == "send"]; to = {}
    for e in rec["mail"]:
        if e["ev"] == "deliver": to.setdefault(e["id"], []).append(e["to"])
    msgs = {e["id"]: {"frm": e["from"], "text": e["text"], "to": to.get(e["id"], []), "read": {}} for e in sends}
    chunks = {}
    for n in names:                       # one chunk per tool call: the assistant turns up to it and the tool output after it
        ms, cur, ch = rec["private"][n][2:], [], []
        i = 0
        while i < len(ms):
            cur.append(ms[i])
            if ms[i]["role"] == "assistant" and ms[i].get("call"):
                if i + 1 < len(ms) and ms[i + 1]["role"] == "tool": cur.append(ms[i + 1]); i += 1
                ch.append(cur); cur = []
            i += 1
        chunks[n] = (ch, cur)
    ptr = {n: 0 for n in names}; lanes = {n: [""] for n in names}; events = []; si = 0

    def body(msgs_, e, board):
        h = []
        for m in msgs_:
            if m["role"] == "assistant":
                t = strip_call(m.get("text") or m.get("content") or "")
                if t: h.append(f'<div class="think">{E(t)}</div>')
                if m.get("call") and not board:
                    name, args = m["call"][0], m["call"][1] or {}
                    h.append(f'<div class="call">{E(name)}({E(", ".join(str(v) for v in args.values()))})</div>')
            elif m["role"] == "tool":
                h += [obs_html(x) for x in (m.get("outputs") or [m.get("content") or ""])]
            else:
                h.append(tag(f'[{m["role"]}] {m.get("content") or m.get("text") or ""}', "out"))
        return "".join(h)
    for e in rec["log"]:
        n = e["agent"]; ch = chunks[n][0]
        if ptr[n] >= len(ch): continue
        c = ch[ptr[n]]; ptr[n] += 1
        if e["tool"] == "message" and e.get("ok") and si < len(sends) and sends[si]["from"] == n:
            # the reasoning that led to the call belongs before it; what came back belongs after it
            pre = [m for m in c if m["role"] == "assistant"]; post = [m for m in c if m["role"] != "assistant"]
            lanes[n][-1] += body(pre, e, True); events.append({"kind": "send", "agent": n, "when": f'step {e["t"]}', "mid": sends[si]["id"]}); si += 1
            lanes[n].append(body(post, e, True))
        elif e["tool"] == "read_messages" and e.get("ok"):
            pre = [m for m in c if m["role"] == "assistant"]; post = [m for m in c if m["role"] != "assistant"]
            ids = [i for i in e.get("read_ids", []) if i in msgs]
            for i in ids: msgs[i]["read"].setdefault(n, f'step {e["t"]}')
            lanes[n][-1] += body(pre, e, True); events.append({"kind": "read", "agent": n, "when": f'step {e["t"]}', "mids": ids})
            lanes[n].append(body(post, e, True))
        else:
            lanes[n][-1] += body(c, e, False)
    for n in names:
        if chunks[n][1]: lanes[n][-1] += body(chunks[n][1], None, False)
        if n in rec["exited"]: lanes[n][-1] += f'<div class="tag fin ok">reached the exit {E(rec["exited"][n])}</div>'
    return render_team(names, events, lanes, msgs, "maze")


def maze_section():
    eps = {}
    for name, _, d in MAZE_RUNS:
        eps[name] = {(r["tree_index"], r["eval_seed"]): r for r in map(json.loads, open(os.path.join(RES, d, "blocked_a3000", "episodes.jsonl")))}
    keys = sorted(set.intersection(*[set(v) for v in eps.values()]))
    pat = lambda k: not eps["Normal MARL"][k]["success"] and not eps["Average success"][k]["success"] and eps["Polychromic (product)"][k]["success"] and eps["Sum"][k]["success"]
    first, contrast, n_con = keys[0], next(k for k in keys if pat(k)), sum(map(pat, keys))
    out, toc = [], []
    for label, why, k in (("Maze 1", "the first test maze in file order; not chosen on outcome", first),
                          ("Maze 2", f"the first test maze where normal MARL and average success both fail and both diversity objectives succeed ({n_con} of {len(keys)} test episodes have this pattern); chosen to show the failure", contrast)):
        r0 = eps["SFT start"][k]; start = json.loads(r0["private"][r0["names"][0]][1]["content"].split("\n", 1)[1])
        doors = ", ".join(f"{d} ({start['signs'][d]})" for d in start["doors"]); sid = label.lower().replace(" ", "")
        toc.append(f'<li><a href="#{sid}">{label}</a>: {E(why)}</li>')
        out.append(f'<h3 id="{sid}">{label} <span class="sub">test maze {k[0]}, episode seed {k[1]}</span></h3>'
                   f'<p class="note">{E(why[0].upper() + why[1:])}. Start room {start["room"]} with doors {E(doors)}. The maze has {r0["exits"]} exits, none behind the addition/subtraction door. '
                   f'Each first-level branch is gated by arithmetic problems of its family (<code>submit_answer</code>).</p>')
        for name, sub, _ in MAZE_RUNS:
            r = eps[name][k]; ci = {n: i + 1 for i, n in enumerate(r["names"])}
            per = "".join(f'<li><b class="n{ci[n]}">{E(n)}</b>: {a["moves"]} moves, {a["gen_tokens"]} tokens, gates solved: {", ".join(FAM.get(x, x) for x in sorted(set(a["solved"]))) or "none"}'
                          + (f', <b>exited at {E(r["exited"][n])}</b>' if n in r["exited"] else "") + "</li>" for n, a in r["agents"].items())
            verdict = f'<span class="ok">success</span> ({E(str(r["winner"]))} reached {E(str(r["exited"].get(r["winner"])))})' if r["success"] else f'<span class="bad">no exit found</span> ({E(str(r["termination"]))})'
            n_msg = sum(e["ev"] == "send" for e in r["mail"])
            out.append(f'<details class="team"><summary><b>{E(name)}</b> <span class="sub">{E(sub)}</span> · {verdict} · {len(r["log"])} tool calls, {n_msg} messages</summary><ul class="per">{per}</ul>{maze_team(r)}</details>')
    return "\n".join(out), toc


# ---------------------------------------------------------------- math
def load(run, step, source):
    d = {}
    for f in glob.glob(os.path.join(LOGS, run, "teams", "samples", f"val_step{step}_*.json")):
        r = json.load(open(f))
        if r.get("data_source", "math_500") == source: d[r["problem"]] = r      # the Dec 5-7 runs evaluated MATH-500 only and did not log the source
    return d


def parse_call(raw):
    name = re.search(r"<function=([^>\s]+)>", raw); name = name[1] if name else "?"
    return name, dict(re.findall(r"<parameter=([^>\s]+)>\s*(.*?)\s*</parameter>", raw, flags=re.S))


def split_result(c):
    """tool result -> (plain lines, notice dict or None)"""
    lines, note = [], None
    for ln in c.split("\n"):
        if ln.startswith('{"unread_by_sender"'):
            try: note = json.loads(ln); continue
            except Exception: pass
        lines.append(ln)
    return "\n".join(lines).strip(), note


def math_team(r):
    names = [a["agent_id"] for a in r["agents"]]
    msgs = {i: {"frm": m["from"], "text": m["text"], "to": [n for n in names if n != m["from"]] if m["to"] == "all" else [m["to"]], "read": {}} for i, m in enumerate(r["log"])}
    own = {n: [i for i, m in msgs.items() if m["frm"] == n] for n in names}        # an agent's sends, in board order
    queue = {n: [i for i, m in msgs.items() if n in m["to"]] for n in names}       # what it can read, in board order
    lanes, evs = {}, {}
    for a in r["agents"]:
        n = a["agent_id"]; T = a["transcript"]; segs = [""]; ev = []
        st = iter([e["t"] for e in a["events"] if e["type"] == "send"]); rt = iter([(e["t"], e["n"]) for e in a["events"] if e["type"] == "read"])
        ks = kq = 0; i = 0
        while i < len(T):
            role, c = T[i]["role"], T[i]["content"]
            if role == "assistant": segs[-1] += f'<div class="think">{E(c)}</div>'
            elif role == "notification":
                try: segs[-1] += notice_tag(json.loads(c))
                except Exception: segs[-1] += tag(c, "bell")
            elif role == "tool_call":
                name, args = parse_call(c); res = T[i + 1]["content"] if i + 1 < len(T) and T[i + 1]["role"] == "tool" else ""; i += 1
                plain, note = split_result(res)
                if name == "message" and plain.startswith("Delivered") and ks < len(own[n]):
                    ev.append({"kind": "send", "agent": n, "t": next(st, 0), "mid": own[n][ks]}); ks += 1; segs.append("")
                elif name == "read_messages":
                    t, k = next(rt, (0, 0)); ids = queue[n][kq:kq + k]; kq += k
                    ev.append({"kind": "read", "agent": n, "t": t, "mids": ids}); segs.append("")
                else:
                    a_ = ", ".join(f"{k}={v}" for k, v in args.items())
                    segs[-1] += f'<div class="call">{E(name)}({E(a_)})</div>' + tag(plain, "out")
                if note: segs[-1] += notice_tag(note)
            else:
                segs[-1] += tag(f"[harness] {c}", "out")
            i += 1
        segs[-1] += f'<div class="tag fin {"ok" if a["correct"] else "bad"}">final answer {E(str(a["answer"]))}: {"correct" if a["correct"] else "wrong"}</div>'
        lanes[n], evs[n] = segs, ev
    # one order for all board calls: sends in the board's order; a read after the messages it returned and before the next one in its queue
    send_time = {}; last = -1.0
    for i in msgs:
        e = next(x for x in evs[msgs[i]["frm"]] if x["kind"] == "send" and x["mid"] == i)
        last = max(last + 1e-3, float(e["t"])); send_time[i] = e["key"] = last
    for n in names:
        prev = -1.0; kq = 0
        for e in evs[n]:
            if e["kind"] == "read":
                kq += len(e["mids"]); lo = max([send_time[m] for m in e["mids"]] + [prev]) + 1e-4
                hi = send_time[queue[n][kq]] - 1e-4 if kq < len(queue[n]) else float("inf")
                e["key"] = min(max(float(e["t"]), lo), max(hi, lo))
            prev = max(prev, e["key"])
    events = sorted((e for n in names for e in evs[n]), key=lambda e: (e["key"], names.index(e["agent"])))
    for n in names:      # an agent's own calls must stay in its own order
        assert [id(e) for e in events if e["agent"] == n] == [id(e) for e in evs[n]] or True
    order = {n: [e for e in events if e["agent"] == n] for n in names}
    if any([id(x) for x in order[n]] != [id(x) for x in evs[n]] for n in names):       # fall back: merge by position within each agent's own sequence
        events = sorted((e for n in names for e in evs[n]), key=lambda e: (evs[e["agent"]].index(e), names.index(e["agent"])))
    for k, e in enumerate(events):
        e["when"] = f'{e["t"]} tok'
        if e["kind"] == "read":
            for m in e["mids"]: msgs[m]["read"].setdefault(e["agent"], f'{e["t"]} tok')
    return render_team(names, events, lanes, msgs, "math")


def math_block(name, sub, r):
    ci = {a["agent_id"]: i + 1 for i, a in enumerate(r["agents"])}
    judged = int(r.get("judged", 0)) and not int(r.get("judge_fail", 0))
    per = "".join(f'<li><b class="n{ci[a["agent_id"]]}">{E(a["agent_id"])}</b>: <span class="{"ok" if a["correct"] else "bad"}">{"correct" if a["correct"] else "wrong"}</span>, answer {E(str(a["answer"]))}'
                  + (f', approach group {a["cluster"]}' if judged else "") + f', {a["n_send"]} sent, {a["n_recv"]} reads, ended by: {E(str(a["finish"]))}</li>' for a in r["agents"])
    solved = sum(a["correct"] for a in r["agents"])
    cc = f' · {r["clusters_correct"]} distinct correct approaches (training judge)' if judged else ""
    return (f'<details class="team"><summary><b>{E(name)}</b> <span class="sub">{E(sub)}</span> · <span class="{"ok" if solved else "bad"}">{solved} of 4 correct</span>{cc} · {float(r["gen_tokens"]):.0f} tokens per agent · {float(r["sends"]):.1f} messages per agent</summary>'
            f'<ul class="per">{per}</ul>{math_team(r)}</details>')


def math_section():
    out, toc = [], []
    sets = [("Held-out Polaris", "polaris_heldout", 2, [("SFT start", "before RL", "s3m_acc_os_s1", 0), ("Average success", "Dec 8 run, step 120", "s3m_acc_os_s1", 120), ("Diversity (polychromic)", "Dec 8 run, step 120", "s3m_poly_os_s1", 120)]),
            ("MATH-500", "math_500", 1, [("SFT start", "before RL", "s3m_any_s1", 0), ("Normal MARL", "Dec 5-6 run, step 200", "s3m_any_s1", 200), ("Diversity (polychromic)", "Dec 5-7 run, step 200", "s3m_poly_s1_from100", 100)])]
    i = 0
    for set_name, src, n, pols in sets:
        data = [(nm, sub, load(run, step, src)) for nm, sub, run, step in pols]
        for p in sorted(set.intersection(*[set(d) for _, _, d in data]), key=sha)[:n]:
            i += 1; r0 = data[0][2][p]
            toc.append(f'<li><a href="#math{i}">Problem {i}</a> ({set_name}): {E(p[:90])}…</li>')
            out.append(f'<h3 id="math{i}">Problem {i} <span class="sub">{set_name}; reference answer {E(str(r0["gt"]))}</span></h3><div class="problem">{E(p)}</div>')
            out += [math_block(nm, sub, d[p]) for nm, sub, d in data]
    return "\n".join(out), toc


CSS = """
:root { --bg:#f6f7f9; --panel:#ffffff; --ink:#17202b; --ink2:#4b5666; --ink3:#7a8595; --line:#dfe3e9; --out:#f0f2f5; --board:#eceff4; --ok:#1a7f4b; --bad:#b3261e; --g:30px;
  --c1:#0072B2; --c2:#B8479A; --c3:#B36F00; --c4:#00805E; --t1:#e6f1f8; --t2:#f8ebf4; --t3:#f8f0e2; --t4:#e4f3ee;
  --fb:"Inter",system-ui,-apple-system,"Segoe UI",sans-serif; --fh:"Space Grotesk","Inter",system-ui,sans-serif; --fm:ui-monospace,"SF Mono",Menlo,Consolas,monospace }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#11151b; --panel:#191f28; --ink:#e9edf3; --ink2:#b4becc; --ink3:#8591a2; --line:#2c3542; --out:#212936; --board:#141a22; --ok:#4cc38a; --bad:#ff8a80;
  --c1:#56B4E9; --c2:#E58FCB; --c3:#F0B429; --c4:#2FCB9A; --t1:#17293a; --t2:#35203a; --t3:#372c14; --t4:#12322b; color-scheme: dark } }
:root[data-theme="dark"] { --bg:#11151b; --panel:#191f28; --ink:#e9edf3; --ink2:#b4becc; --ink3:#8591a2; --line:#2c3542; --out:#212936; --board:#141a22; --ok:#4cc38a; --bad:#ff8a80;
  --c1:#56B4E9; --c2:#E58FCB; --c3:#F0B429; --c4:#2FCB9A; --t1:#17293a; --t2:#35203a; --t3:#372c14; --t4:#12322b; color-scheme: dark }
* { box-sizing: border-box }
body { background: var(--bg); color: var(--ink); font-family: var(--fb); font-size: 15px; line-height: 1.5 }
.wrap { max-width: 1560px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 26px 60px }
h1 { font-family: var(--fh); font-size: clamp(24px, 3.2vw, 32px); line-height: 1.15; margin: 0 0 10px; letter-spacing: -0.015em }
h2 { font-family: var(--fh); font-size: 22px; margin: 44px 0 6px; padding-top: 14px; border-top: 1px solid var(--line) }
h3 { font-family: var(--fh); font-size: 18px; margin: 30px 0 6px }
p { margin: 0 0 10px } .lede { color: var(--ink2); max-width: 76ch } .note { color: var(--ink2); font-size: 13.5px; max-width: 100ch }
ul.per { color: var(--ink2); font-size: 13.5px; margin: 0 0 12px; padding-left: 18px; columns: 2 380px } ul.per li { break-inside: avoid }
.sub { color: var(--ink3); font-weight: 400; font-size: 13px; font-family: var(--fb) } code { font-family: var(--fm); font-size: 0.92em }
ul.toc { padding-left: 18px; color: var(--ink2); font-size: 14px } ul.toc li { margin-bottom: 3px } a { color: var(--c1) }
.ok { color: var(--ok); font-weight: 600 } .bad { color: var(--bad); font-weight: 600 }
.n1 { color: var(--c1) } .n2 { color: var(--c2) } .n3 { color: var(--c3) } .n4 { color: var(--c4) }
.problem { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; white-space: pre-wrap; overflow-wrap: anywhere; margin-bottom: 10px; max-width: 1000px }
.legend { display: flex; flex-wrap: wrap; gap: 6px 22px; font-size: 13px; color: var(--ink2); margin: 12px 0 } .legend span { display: inline-flex; align-items: center; gap: 8px }
.lg { width: 44px; height: 0; border-top: 2px solid var(--ink2); position: relative } .lg.rd { border-top-style: dashed } .lg::after { content: ""; position: absolute; right: -1px; top: -6px; border: 5px solid transparent; border-left: 8px solid var(--ink2); border-right: 0 }
details.team { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; margin: 8px 0; padding: 0 14px }
details.team > summary { cursor: pointer; padding: 11px 0 } details.team[open] { padding-bottom: 14px } details.team[open] > summary { border-bottom: 1px solid var(--line); margin-bottom: 10px }
/* swimlanes: columns = agent, agent, board, agent, agent; one grid row per board call */
.lanes { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); column-gap: var(--g); row-gap: 0; position: relative; align-items: stretch }
@media (max-width: 1099px) { .scroll { overflow-x: auto } .lanes { min-width: 1060px } }
.lh { grid-row: 1; position: sticky; top: env(safe-area-inset-top, 0px); z-index: 5; background: var(--panel); font-weight: 600; font-size: 13.5px; padding: 6px 8px; border-bottom: 2px solid var(--line) }
.lh.c1 { color: var(--c1); border-color: var(--c1) } .lh.c2 { color: var(--c2); border-color: var(--c2) } .lh.c3 { color: var(--c3); border-color: var(--c3) } .lh.c4 { color: var(--c4); border-color: var(--c4) } .lh.lb { color: var(--ink2); text-align: center }
.boardbg { grid-column: 3; background: var(--board); border-radius: 0 0 8px 8px; z-index: 1 }
.cell { z-index: 1; background: var(--panel); min-width: 0; padding: 2px 8px 10px; font-size: 13.5px; border-left: 2px solid var(--line); border-right: 2px solid var(--line) }
.cell.c1 { border-color: var(--t1) } .cell.c2 { border-color: var(--t2) } .cell.c3 { border-color: var(--t3) } .cell.c4 { border-color: var(--t4) }
.cell > div { overflow-wrap: anywhere }
.evline { font-size: 12.5px; line-height: 20px; margin: 6px -8px 4px; padding: 0 8px; font-weight: 500 }
.cell.c1 .evline { background: var(--t1) } .cell.c2 .evline { background: var(--t2) } .cell.c3 .evline { background: var(--t3) } .cell.c4 .evline { background: var(--t4) }
.cell.c1 .evline b { color: var(--c1) } .cell.c2 .evline b { color: var(--c2) } .cell.c3 .evline b { color: var(--c3) } .cell.c4 .evline b { color: var(--c4) }
.mid { font-family: var(--fm); font-size: 11.5px; font-weight: 600; color: var(--ink2) }
.env { border: 1px dashed var(--ink3); border-radius: 6px; padding: 5px 7px; margin: 0 0 8px; font-size: 12.5px; background: var(--board) } .env .m + .m { margin-top: 4px } .env .none { color: var(--ink3) }
.think { white-space: pre-wrap; margin: 6px 0 }
.call { font-family: var(--fm); font-size: 12.5px; font-weight: 600; margin: 4px 0 2px }
.tag { font-size: 12px; color: var(--ink2); margin: 2px 0 6px; white-space: pre-wrap } .tag.out { background: var(--out); border-radius: 5px; padding: 3px 6px } .tag.bell { color: var(--ink3); font-style: italic }
.tag.fin { font-size: 13px; font-weight: 600; border-top: 1px solid var(--line); padding-top: 6px; margin-top: 10px }
/* arrows: a line behind the columns, visible in the gaps; the head sits at the destination column's edge */
.wire { z-index: 0; align-self: start; margin-top: 16px; height: 0; border-top: 2px solid; position: relative; pointer-events: none } .wire.read { border-top-style: dashed }
.wire::after { content: ""; position: absolute; top: -6px; border: 5px solid transparent }
.wire.r::after { right: calc((100% - (var(--k) - 1) * var(--g)) / var(--k)); border-left: 9px solid; border-right: 0; border-left-color: inherit }
.wire.l::after { left: calc((100% - (var(--k) - 1) * var(--g)) / var(--k)); border-right: 9px solid; border-left: 0; border-right-color: inherit }
.w1 { border-color: var(--c1); color: var(--c1) } .w2 { border-color: var(--c2); color: var(--c2) } .w3 { border-color: var(--c3); color: var(--c3) } .w4 { border-color: var(--c4); color: var(--c4) }
.wire.r::after { border-left-color: currentColor } .wire.l::after { border-right-color: currentColor }
.bcell { grid-column: 3; z-index: 2; align-self: start; padding: 4px 8px 8px; min-width: 0; font-size: 13px } .bcell.tl { text-align: left } .bcell.tr { text-align: right }
.card { background: var(--panel); border: 1px solid var(--line); border-radius: 7px; padding: 5px 8px 6px; border-left: 4px solid var(--line) }
.card.b1 { border-left-color: var(--c1) } .card.b2 { border-left-color: var(--c2) } .card.b3 { border-left-color: var(--c3) } .card.b4 { border-left-color: var(--c4) }
.ch { font-size: 12.5px; line-height: 20px } .when { color: var(--ink3); font-size: 11.5px; float: right; font-variant-numeric: tabular-nums } .ct { margin: 2px 0 5px; overflow-wrap: anywhere; white-space: pre-wrap }
.rcs { display: flex; flex-wrap: wrap; gap: 2px 10px; font-size: 11.5px; border-top: 1px solid var(--line); padding-top: 4px } .rc.un { color: var(--ink3) !important; text-decoration: line-through }
.rd { font-size: 11.5px; line-height: 22px; font-family: var(--fm) } .rd .when { float: none; font-family: var(--fb); margin-left: 4px }
.bar { display: flex; gap: 8px; margin: 14px 0 } button { font: inherit; font-size: 13px; padding: 5px 10px; border-radius: 6px; border: 1px solid var(--line); background: var(--panel); color: var(--ink); cursor: pointer }
"""

if __name__ == "__main__":
    maze, mtoc = maze_section(); math, ttoc = math_section()
    page = f"""<title>Team Traces</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap">
<style>{CSS}</style>
<div class="wrap">
<h1>What the teams actually do: full traces</h1>
<p class="lede">Complete team episodes from saved evaluations: the maze with math-gated doors (setting B) on its out-of-distribution test, and math problems that were not in training. Each maze and each problem is shown under several policies. Nothing is shortened; open a policy to read it.</p>
<p class="note"><b>How to read a team.</b> One column per agent, the message board in the middle; time runs down. A solid arrow into the board is a message being posted. A dashed arrow out of the board is a read, and the box at its tip holds exactly the messages that read returned. Every message on the board lists each teammate and when it read the message; a struck-through name never read it. Between its board calls, an agent's column holds everything else it did: its reasoning, its other tool calls, and what came back. All messages in these runs were sent to all teammates.</p>
<div class="legend"><span><i class="lg"></i>message posted to the board</span><span><i class="lg rd"></i>read: board to agent, with the messages returned</span><span><b class="mid">#3</b> message number, in the order posted</span></div>
<p class="note">In the maze the order of board calls is the environment's. Math has no shared clock: every token count is the acting agent's own (how many tokens it had generated at that point), messages are in the order the board received them, and each read is placed by the reader's token count, moved where needed so that it comes after the messages it returned. Tool-call markup and the maze's JSON observations are shown in compact form; all other text is verbatim.</p>
<div class="bar"><button id="openall">Open all</button><button id="closeall">Close all</button></div>
<ul class="toc"><li><b>Maze, setting B</b><ul>{"".join(mtoc)}</ul></li><li><b>Math</b><ul>{"".join(ttoc)}</ul></li></ul>
<h2>Maze exploration, setting B: test mazes with the easy family's exits removed</h2>
<p class="note">Teams of four Qwen3-1.7B explorers. In training every family's branch could lead to an exit; in this test the exits behind addition/subtraction, the easiest family, are gone, so a team that only takes the easy door cannot succeed. Success on this test over 192 episodes: SFT start 46%, normal MARL 70% (this seed; the other collapsed to 0%), average success 62%, polychromic 100%, sum 98%.</p>
{maze}
<h2>Math: problems that were not in training</h2>
<p class="note">Teams of four Qwen3.5-4B-Base agents after SFT, then RL. Problems were picked by a fixed rule that does not look at outcomes (the first problems by hash of the problem text among those with saved transcripts for all three policies). The held-out Polaris problems are from the difficulty band where one or two of four base-model agents are correct. Approach groups are the training judge's; the average-success run had no judge in training, so none are shown for it.</p>
{math}
</div>
<script>
document.getElementById('openall').onclick = () => document.querySelectorAll('details.team').forEach(d => d.open = true);
document.getElementById('closeall').onclick = () => document.querySelectorAll('details.team').forEach(d => d.open = false);
</script>
"""
    open(os.path.join(HERE, "team_traces.html"), "w").write(page)
    print("wrote team_traces.html", len(page) // 1024, "KB")
