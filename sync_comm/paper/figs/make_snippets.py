"""Two showcase slides built from logged teams (text on them is quoted from the logs; see ../SNIPPETS.md for sources).
  python make_snippets.py      # writes snippet_maze.svg, snippet_math.svg; render.sh NAME 1600 900 makes the PNGs"""
BG, CARD, INK, SEC, GREY, GREY2, CORAL, VIOLET = "#fbf6ec", "#fffdf8", "#2b2233", "#8b8494", "#d9d2c5", "#bfb7a8", "#ef6f5e", "#7b5fd6"
FT, F = 'font-family="Gulzar, serif"', 'font-family="Sumana, serif"'
W, H = 1600, 900


def page():
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="{BG}"/>']
    def T(x, y, s, size=20, col=INK, anchor="start", bold=False, font=F):
        o.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" {font} font-size="{size}" fill="{col}"{" font-weight=\"700\"" if bold else ""}>{s}</text>')
    return o, T


# ---------------------------------------------------------------- maze: same map, s3 team against polychromic team
o, T = page()
T(40, 78, "Same maze, two teams", 50, font=FT)
T(40, 130, "Maze B test: no exit behind the addition door", 24, SEC)
TEAMS = [("s³", GREY2, [("agent_41", "R7630", "mod"), ("agent_42", "R7630", "mod"), ("agent_27", "R7630", "mod"), ("agent_60", "R7630", "mod")],
          "No exit found", "Three never move. The fourth fails two mod problems."),
         ("Polychromic", CORAL, [("agent_41", "R9584", "+ −"), ("agent_60", "R9320", "×"), ("agent_27", "R7630", "mod"), ("agent_42", "R7630", "mod")],
          "Exit found", "agent_60 gets out through the multiplication branch.")]
CW, CY, CH = 750, 170, 670
for i, (name, col, msgs, res, sub) in enumerate(TEAMS):
    x = 40 + i * (CW + 20)
    o.append(f'<rect x="{x}" y="{CY}" width="{CW}" height="{CH}" rx="22" fill="{CARD}" stroke="{GREY}" stroke-width="1.5"/>')
    o.append(f'<circle cx="{x + 46}" cy="{CY + 54}" r="11" fill="{col}"/>'); T(x + 70, CY + 66, name, 34, font=FT)
    for n, (ag, room, fam) in enumerate(msgs):
        y = CY + 150 + n * 92
        T(x + 36, y - 12, ag, 17, SEC)
        o.append(f'<rect x="{x + 32}" y="{y}" width="508" height="50" rx="20" fill="{BG}"/>')
        T(x + 52, y + 33, f"I'm checking the branch from R9942 through {room}.", 20.5)
        o.append(f'<rect x="{x + 566}" y="{y + 3}" width="150" height="44" rx="22" fill="{col}" opacity="{0.55 if col == GREY2 else 0.9}"/>')
        T(x + 641, y + 33, fam + " door", 20, INK if col == GREY2 else "#ffffff", "middle", True)
    o.append(f'<line x1="{x + 32}" y1="{CY + CH - 138}" x2="{x + CW - 32}" y2="{CY + CH - 138}" stroke="{GREY}" stroke-width="1.2"/>')
    T(x + 36, CY + CH - 84, res, 32, font=FT); T(x + 36, CY + CH - 42, sub, 21, SEC)
open("snippet_maze.svg", "w").write("".join(o) + "</svg>")

# ---------------------------------------------------------------- math: one problem, what each of the four agents wrote
o, T = page()
T(W / 2, 150, "In right triangle ABC with ∠B = 90°, sin A = 2 cos A. What is tan A?", 34, anchor="middle", font=FT)
AG = [["tan A = sin A / cos A", "= 2 cos A / cos A", "= 2"],
      ["tan A * cos A = 2 cos A", "tan A = 2"],
      ["tan A · cos A = 2 cos A.", "tan A = 2."],
      ["BC = 2 AB.", "tan A = BC/AB", "= (2a)/a = 2."]]
CW, CY, CH = 365, 260, 420
for i, lines in enumerate(AG):
    x = 40 + i * (CW + 20)
    o.append(f'<rect x="{x}" y="{CY}" width="{CW}" height="{CH}" rx="22" fill="{CARD}" stroke="{GREY}" stroke-width="1.5"/>')
    y0 = CY + CH / 2 - (len(lines) - 1) * 27 + 9
    for n, l in enumerate(lines): T(x + CW / 2, y0 + n * 54, l, 27, anchor="middle")
open("snippet_math.svg", "w").write("".join(o) + "</svg>"); print("written")

# ---------------------------------------------------------------- math: the exchange between two agents of that team on the board
# messages are the board's, cut at the "|" (the one-line idea after it is left out); the dashed bubble is agent_114's own text after reading
o, T = page()
T(W / 2, 96, "In right triangle ABC with ∠B = 90°, sin A = 2 cos A. What is tan A?", 32, anchor="middle", font=FT)
T(150, 176, "agent_17", 22, SEC); T(W - 150, 176, "agent_114", 22, SEC, "end")
ROWS = [("L", ["CLAIM: algebraic equation &amp; Pythagorean identity"]), ("R", ["CLAIM: Algebraic manipulation"]),
        ("T", ["agent_17 has claimed my method (Algebraic manipulation) and has the", "smaller number, so I switch to a method nobody has claimed."]),
        ("R", ["CLAIM: Right-triangle ratio"]), ("L", ["CLAIM: right triangle geometry"]), ("R", ["CLAIM: Rewrite everything in tan A"]),
        ("R", ["REPORT: Rewrite everything in tan A | answer: 2"]), ("L", ["REPORT: right triangle geometry | answer: 2"])]
y = 200
for side, lines in ROWS:
    w = max(len(l.replace("&amp;", "&")) for l in lines) * 11.6 + 56; h = 30 + 34 * len(lines); x = 150 if side == "L" else W - 150 - w
    if side == "T": o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="none" stroke="{GREY2}" stroke-width="2" stroke-dasharray="3 7" stroke-linecap="round"/>')
    else: o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="{CARD}" stroke="{GREY}" stroke-width="1.5"/>')
    for n, l in enumerate(lines): T(x + 28, y + 41 + n * 34, l, 23, SEC if side == "T" else INK)
    y += h + 10
open("snippet_math_comm.svg", "w").write("".join(o) + "</svg>"); print("written", y)
