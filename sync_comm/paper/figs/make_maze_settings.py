"""The maze settings figure for the talk, in the paper style of the other figures (same diagrams as the Dec 2 recap page:
the real depth-2 tree, 3 doors per junction, corridors of 10 rooms, 9 dead ends, 121 rooms).
  python make_maze_settings.py      # writes maze_settings.svg, maze_settings_A.svg, maze_settings_B.svg; render.sh makes the PNGs"""
import math
BG, INK, SEC, GREY, GREY2, CORAL, VIOLET = "#fbf6ec", "#2b2233", "#8b8494", "#d9d2c5", "#bfb7a8", "#ef6f5e", "#7b5fd6"
FT, F = 'font-family="Gulzar, serif"', 'font-family="Sumana, serif"'


def maze(exits, locks=False, fams=False):
    st, o = 6.0, []
    pts, leaves, segs = [], [], []
    for j in range(3):
        a = math.radians(-90 + 120 * j); jx, jy = 10 * st * math.cos(a), 10 * st * math.sin(a)
        segs.append((0, 0, jx, jy, a)); pts += [(k * st * math.cos(a), k * st * math.sin(a)) for k in range(1, 11)]
        for i in range(3):
            b = math.radians(-90 + 120 * j + (i - 1) * 42); lx, ly = jx + 10 * st * math.cos(b), jy + 10 * st * math.sin(b)
            segs.append((jx, jy, lx, ly, b)); pts += [(jx + k * st * math.cos(b), jy + k * st * math.sin(b)) for k in range(1, 10)]; leaves.append((lx, ly, 3 * j + i))
    for x0, y0, x1, y1, _ in segs:
        o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{GREY}" stroke-width="5.2" stroke-linecap="round"/>')
    for x, y in pts:
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.2" fill="{SEC}"/>')
    if locks:
        for x0, y0, x1, y1, a in segs:
            mx, my, px, py = (x0 + x1) / 2, (y0 + y1) / 2, -math.sin(a), math.cos(a)
            o.append(f'<line x1="{mx - 5 * px:.1f}" y1="{my - 5 * py:.1f}" x2="{mx + 5 * px:.1f}" y2="{my + 5 * py:.1f}" stroke="{INK}" stroke-width="2.6" stroke-linecap="round"/>')
    if fams:
        for j, lab in enumerate(["+ −", "mod", "×"]):
            a = math.radians(-90 + 120 * j); px, py = -math.sin(a), math.cos(a); s = -1 if j == 1 else 1
            x, y = 7.6 * st * math.cos(a) + s * 16 * px, 7.6 * st * math.sin(a) + s * 16 * py
            o.append(f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" {F} font-size="15" font-weight="700" fill="{VIOLET}">{lab}</text>')
    for x, y, idx in leaves:
        if idx in exits:
            o.append(f'<rect x="{x - 5.4:.1f}" y="{y - 5.4:.1f}" width="10.8" height="10.8" rx="3" fill="{CORAL}"/>')
        else:
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{BG}" stroke="{GREY2}" stroke-width="1.5"/><path d="M{x - 2:.1f} {y - 2:.1f}L{x + 2:.1f} {y + 2:.1f}M{x + 2:.1f} {y - 2:.1f}L{x - 2:.1f} {y + 2:.1f}" stroke="{GREY2}" stroke-width="1.3" stroke-linecap="round"/>')
    o.append(f'<circle cx="0" cy="0" r="5.4" fill="{BG}" stroke="{INK}" stroke-width="2.4"/>')
    return "".join(o)


A = [("Training", "Every dead end is an exit", maze(set(range(9)))), ("Test", "One exit", maze({4}))]
B = [("Training", "All exits open", maze(set(range(9)), True, True)), ("Test", "No exit behind the easy family", maze({3, 4, 5, 6, 7, 8}, True, True)), ("Test", "One exit", maze({7}, True, True))]
PW, PH, SC = 300, 292, 1.16          # panel width, maze height, maze scale


def group(x, title, panels):
    o = f'<text x="{x + 8}" y="64" {FT} font-size="30" fill="{INK}">{title}</text><line x1="{x + 8}" y1="84" x2="{x + PW * len(panels) - 8}" y2="84" stroke="{INK}" stroke-width="1.6" stroke-linecap="round"/>'
    for i, (tag, cap, m) in enumerate(panels):
        cx = x + PW * i + PW / 2; col = SEC if tag == "Training" else CORAL
        o += f'<text x="{cx}" y="128" text-anchor="middle" {F} font-size="17" font-weight="700" fill="{col}" letter-spacing="1.5">{tag.upper()}</text>'
        o += f'<g transform="translate({cx} {150 + 132 * SC}) scale({SC})">{m}</g>'
        o += f'<text x="{cx}" y="{150 + PH + 22}" text-anchor="middle" {F} font-size="20" fill="{INK}">{cap}</text>'
    return o


def key(cx, y, locks):
    items = [(f'<circle cx="0" cy="0" r="6.5" fill="{BG}" stroke="{INK}" stroke-width="2.6"/>', "start, all four explorers"), (f'<rect x="-6.5" y="-6.5" width="13" height="13" rx="3.6" fill="{CORAL}"/>', "exit"),
             (f'<circle cx="0" cy="0" r="5.4" fill="{BG}" stroke="{GREY2}" stroke-width="1.8"/><path d="M-2.6 -2.6L2.6 2.6M2.6 -2.6L-2.6 2.6" stroke="{GREY2}" stroke-width="1.6" stroke-linecap="round"/>', "dead end")]
    if locks: items.append((f'<line x1="0" y1="-7" x2="0" y2="7" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>', "door locked by a math problem"))
    ws = [30 + 8.3 * len(t) for _, t in items]; x = cx - (sum(ws) + 26 * (len(items) - 1)) / 2; o = ""
    for (g, t), w in zip(items, ws):
        o += f'<g transform="translate({x + 8} {y})">{g}</g><text x="{x + 24}" y="{y + 6}" {F} font-size="18" fill="{SEC}">{t}</text>'; x += w + 26
    return o


def page(groups, locks):
    n = sum(len(p) for _, p in groups); W = 40 + PW * n + 50 * (len(groups) - 1) + 40; H = 580
    o = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="{BG}"/>'; x = 40
    for title, panels in groups:
        o += group(x, title, panels); x += PW * len(panels) + 50
    return o + key(W / 2, H - 38, locks) + "</svg>", W, H


for name, groups, locks in (("maze_settings", [("Setting A · plain maze", A), ("Setting B · math-locked doors", B)], True), ("maze_settings_A", [("Setting A · plain maze", A)], False), ("maze_settings_B", [("Setting B · math-locked doors", B)], True)):
    svg, W, H = page(groups, locks); open(name + ".svg", "w").write(svg); print(name, W, H)
