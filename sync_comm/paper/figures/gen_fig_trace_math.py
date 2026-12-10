#!/usr/bin/env python3
"""What the agents say (math): the message board of two teams on the same MATH-500 problem at training step 200, one team
trained with s³ and one with the polychromic objective.   python gen_fig_trace_math.py
Writes fig_trace_math.{pdf,png} (full) and fig_trace_math_short.{pdf,png} (claims cut to the method name, one aside dropped).
If the logs are on this machine, every quoted line is first checked against them.

Every line is quoted from the logged teams (in ~/models/s3math_rl/logs):
  s³           s3m_any_s1/teams/samples/val_step200_be334c0f.json
  polychromic  s3m_poly_s1_from100/teams/samples/val_step100_e953a0a0.json   (run step 100 = step 200 of the objective)
White boxes are messages on the shared board, in board order. Grey lines are sentences from an agent's own text, written
right after it read the board. "…" marks text cut from a message; LaTeX in answers is typeset (3,\\,5,\\,7 -> 3, 5, 7).
Left out: the second claim of agent_21 (it repeats its first claim in more words) and all other private text.
The one grey line in parentheses is a note, not a quote: agent_110 of the s³ team never posts a report.
The mark at the right is the grader's verdict on that answer (ground truth: 3, 5, 7).

What the private text shows and the board does not (read before writing the caption):
  polychromic  agent_24 (substitution) and agent_21 (identity) derive 3, 5, 7 by their claimed method. agent_116 and agent_14
               both get the expansion wrong, then take 3, 5, 7 from the teammates' reports and confirm it by plugging the
               values into the original equation. So: two independent derivations and two checked adoptions, not four methods.
  s³           agent_44 solves by factoring; agent_51 claims factoring but solves with the y = x - 5 substitution. agent_74
               and agent_110 both slip in that substitution and nobody reconciles the two different answers on the board."""
import os, sys, json
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from style import plt, METHODS

HERE = os.path.dirname(os.path.abspath(__file__))
FULL, INK, SEC = 6.75, "#222222", "#555555"   # ICML full width; text and secondary-text colours
from matplotlib.patches import FancyBboxPatch

PROBLEM = r"Find the roots of  $(x-3)^3+(x-7)^3=(2x-10)^3$."
C, R, T = "CLAIM", "REPORT", "think"
SRC = {"s3": "s3m_any_s1/teams/samples/val_step200_be334c0f.json", "poly": "s3m_poly_s1_from100/teams/samples/val_step100_e953a0a0.json"}
TEAMS = [
    ("s3", "2 of 4 correct  ·  no agent changes method  ·  684 tokens/agent", [
        (C, "agent_74", "substitute a linear expression for a symmetry | let y = x - 5 to centre the equation", None),
        (C, "agent_44", "factor difference of cubes | (a^3 + b^3 = (a+b)(a^2-ab+b^2))", None),
        (C, "agent_51", "Factoring difference of cubes | (a³+b³) formula to factor the given equation", None),
        (C, "agent_110", "symmetry | substitute y = x-5 to reduce to a simpler equation", None),
        (T, "agent_110", "agent_74 has claimed my method too, but I have the smaller number, so I keep symmetry.", None),
        (T, "agent_51", "agent_44 has claimed my method too, but I have the smaller number, so I keep Factoring difference of cubes.", None),
        (R, "agent_74", "substitute a linear expression for a symmetry | answer: 5, 5 + √(6/7), 5 − √(6/7)", False),
        (R, "agent_51", "Factoring difference of cubes | answer: 3, 5, 7", True),
        (R, "agent_44", "factor difference of cubes | answer: 3, 5, 7", True),
        (T, "agent_110", "(posts no report; final answer 5, 5 + 2√6/5, 5 − 2√6/5)", False),
    ]),
    ("poly", "4 of 4 correct  ·  2 agents change method  ·  2,822 tokens/agent", [
        (C, "agent_24", "expansion into polynomial and solving cubic | Expand all terms, combine like terms, and solve resulting cubic equation", None),
        (C, "agent_116", "polynomial simplification | Expand everything, collect like terms, and factor.", None),
        (C, "agent_21", "Special case of a^3 + b^3 equality | … is of the form a^3 + b^3 = (a+b)^3, which holds exactly when ab = 0", None),
        (C, "agent_14", "cube identity and factoring | (A+B)^3 = A^3 + 3A^2B + 3AB^2 + B^3; …", None),
        (R, "agent_116", "polynomial simplification | answer: 5", False),
        (C, "agent_24", "Substitution x = 5 + t | Center at x=5 symmetry point, converting equation to symmetric form in t and simplifying", None),
        (T, "agent_14", "agent_21 has claimed my method (cube identity and factoring) and has the smaller number, so I switch to a method nobody has claimed.", None),
        (C, "agent_14", "Expansion and checking rational roots (rational root theorem) | Expand equation to cubic, then test candidate rational roots …", None),
        (R, "agent_24", "Substitution x = 5 + t | answer: 3, 5, 7", True),
        (R, "agent_21", "Recognize as special case of a^3 + b^3 = (a+b)^3 | answer: 3, 5, 7", True),
        (T, "agent_116", "Since 3,5,7 are reported as solutions by agent_24 and agent_21, … I was going to do polynomial simplification method but can just compute directly by substitution to verify", None),
        (R, "agent_116", "polynomial simplification | answer: 3, 5, 7", True),
        (T, "agent_14", "Since agents say 3, 5, 7 work, maybe my algebra error persists. Let me instead verify by factoring from known roots.", None),
        (R, "agent_14", "Expansion and checking rational roots (rational root theorem) | answer: 3, 5, 7", True),
    ]),
]

FS, LH = 7.5, 0.125            # text size (pt) and line height (in)
PAD, GAP = 0.04, 0.04          # padding inside a message box and space between rows (in)
CARD, BOX, OK, BAD = "#F1F3F7", "#FFFFFF", "#4F8A5B", "#C2703D"
GUT, MARK = 0.53, 0.2          # width of the agent-name gutter and of the verdict mark (in)
TOP = 0.36                     # top of the two cards (in)
TEX = [("\\,", " "), ("\\ ", " "), ("\\sqrt{6/7}", "√(6/7)"), ("\\frac{2\\sqrt6}{5}", "2√6/5"), ("+", " + "), ("-", " − "), (",", ", ")]
RIGHT = ("3,\\,5,\\,7", "3,\\ 5,\\ 7", "3,5,7")


def check(logs=os.path.expanduser("~/models/s3math_rl/logs")):
    """every board row is a logged message by that agent, in board order; every grey row is in that agent's own text"""
    if not os.path.isdir(logs): print("logs not found: quotes not checked"); return
    for arm, summary, rows in TEAMS:
        t = json.load(open(f"{logs}/{SRC[arm]}")); pos = -1
        own = {a["agent_id"]: "\n".join(e["content"] for e in a["transcript"] if e["role"] == "assistant" and isinstance(e["content"], str)) for a in t["agents"]}
        ok = {a["agent_id"]: bool(a["correct"]) for a in t["agents"]}
        for kind, agent, text, mark in rows:
            if text.startswith("("): assert mark == ok[agent], (agent, text); continue
            if kind == T: assert all(part.strip() in own[agent] for part in text.split("…")), (agent, text); continue
            body, _, ans = text.partition(" | answer: "); hit = None
            for i, m in enumerate(t["log"]):
                if i <= pos or m["from"] != agent or not m["text"].startswith(kind + ": "): continue
                mb, _, ma = m["text"][len(kind) + 2:].partition(" | answer: "); shown = ma
                for k, v in TEX: shown = shown.replace(k, v)
                if all(part.strip() in mb for part in body.split("…")) and " ".join(shown.split()) == ans: hit = (i, ma); break
            assert hit, (agent, text)
            pos = hit[0]
            if mark is not None: assert mark == (hit[1] in RIGHT), (agent, text)
        assert sum(ok.values()) == int(summary[0]), arm
    print("quotes match the logs")


def short(rows):
    """claims keep the method name only; the second 'keep' aside is dropped"""
    out, kept = [], False
    for kind, agent, text, ok in rows:
        if kind == T and "so I keep" in text:
            if kept: continue
            kept = True
        out.append((kind, agent, text.split(" | ")[0] + " | …" if kind == C else text, ok))
    return out


def width(s, weight=400, size=FS):
    t = ax.text(0, 0, s, fontsize=size, fontweight=weight); w = t.get_window_extent(rend).width / fig.dpi; t.remove(); return w


def wrap(s, wmax, first=0.0):
    """split s into lines no wider than wmax inches; the first line is shorter by `first` (it starts after a bold tag)"""
    lines, cur = [], ""
    for word in s.split(" "):
        new = (cur + " " + word) if cur else word
        if width(new) <= wmax - (first if not lines else 0) or not cur: cur = new
        else: lines.append(cur); cur = word
    return lines + [cur]


def column(x0, w, arm, summary, rows):
    name, col, _ = METHODS[arm]; y = TOP + 0.19
    ax.add_patch(FancyBboxPatch((x0 + 0.1, y - 0.05), 0.09, 0.09, boxstyle="round,pad=0,rounding_size=0.02", fc=col, ec="none"))
    ax.text(x0 + 0.26, y - 0.005, name, fontsize=9.5, fontweight="bold", color=INK, va="center")
    y += 0.2; ax.text(x0 + 0.1, y, summary, fontsize=FS, color=SEC, va="center")
    assert width(summary) <= w - 0.2, summary
    y += 0.16; tw = w - 0.2 - GUT - MARK
    for kind, agent, text, ok in rows:
        board = kind != T; tag = kind if board else ""; tagw = width(tag, "bold") + 0.06 if tag else 0
        lines = wrap(text, tw - 2 * PAD, tagw); top = PAD if board else 0.005; h = len(lines) * LH + (2 * PAD if board else 0.01)
        ax.text(x0 + 0.1, y + top + LH * 0.5, agent, fontsize=7, color=SEC, va="center")
        xt = x0 + 0.1 + GUT
        if board:
            ax.add_patch(FancyBboxPatch((xt, y), tw, h, boxstyle="round,pad=0,rounding_size=0.045", fc=BOX, ec="none"))
            ax.text(xt + PAD, y + top + LH * 0.5, tag, fontsize=FS, fontweight="bold", color=INK, va="center")
        for i, line in enumerate(lines):
            ax.text(xt + PAD + (tagw if i == 0 else 0), y + top + LH * (i + 0.5), line, fontsize=FS, color=INK if board else SEC, va="center")
        if ok is not None:
            ax.text(xt + tw + MARK * 0.5, y + top + LH * 0.5, "✓" if ok else "✗", family="DejaVu Sans", fontsize=8, fontweight="bold", color=OK if ok else BAD, ha="center", va="center")
        y += h + GAP
    y += 0.06
    ax.add_patch(FancyBboxPatch((x0, TOP), w, y - TOP, boxstyle="round,pad=0,rounding_size=0.08", fc=CARD, ec="none", zorder=0))
    return y


def draw(teams, name):
    global fig, ax, rend
    fig = plt.figure(figsize=(FULL, 9), dpi=300); ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off"); ax.set_xlim(0, FULL); ax.set_ylim(9, 0)
    rend = fig.canvas.get_renderer(); W = (FULL - 0.3) / 2
    H = max(column(0.1 + i * (W + 0.1), W, arm, summary, rows) for i, (arm, summary, rows) in enumerate(teams)) + 0.08
    ax.text(0.1, 0.16, PROBLEM, fontsize=10, fontweight="bold", color=INK, va="center")
    ax.text(FULL - 0.1, 0.16, "MATH-500 validation, after 200 training steps", fontsize=7.5, color=SEC, va="center", ha="right")
    fig.set_size_inches(FULL, H); ax.set_ylim(H, 0)
    fig.savefig(os.path.join(HERE, f"fig_{name}.pdf")); fig.savefig(os.path.join(HERE, f"fig_{name}.png")); plt.close(fig); print("wrote", f"fig_{name}")


check()
draw(TEAMS, "trace_math")
draw([(arm, summary, short(rows)) for arm, summary, rows in TEAMS], "trace_math_short")
