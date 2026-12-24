"""One-slide summary of ../../DIVERSITY_OBJECTIVES.md (product vs sum form of the diversity objective), in the talk style.
  python make_objectives_tldr.py     # writes objectives_tldr.svg; render.sh objectives_tldr 1600 900 makes the PNG"""
BG, CARD, INK, SEC, GREY, GREY2, CORAL, VIOLET = "#fbf6ec", "#fffdf8", "#2b2233", "#8b8494", "#d9d2c5", "#bfb7a8", "#ef6f5e", "#7b5fd6"
FT, F = 'font-family="Gulzar, serif"', 'font-family="Sumana, serif"'
W, H = 1600, 900
CW, CY, CH = 750, 210, 560
IN = (CW - 493) / 2      # the graphics were laid out for a 493-wide card: centre them
o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="{BG}"/>']
T = lambda x, y, s, size=20, col=INK, anchor="start", bold=False, font=F: o.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" {font} font-size="{size}" fill="{col}"{" font-weight=\"700\"" if bold else ""}>{s}</text>')
A_ = f'<tspan fill="{CORAL}" font-weight="700">A</tspan>'; B_ = f'<tspan fill="{VIOLET}" font-weight="700">B</tspan>'

T(40, 78, "Product or sum?", 50, font=FT)
T(40, 150, f'{A_} = accuracy × diversity', 30); T(520, 150, f'{B_} = ½ accuracy + ½ diversity', 30)


def card(i, title):
    x = 40 + i * (CW + 20)
    o.append(f'<rect x="{x}" y="{CY}" width="{CW}" height="{CH}" rx="22" fill="{CARD}" stroke="{GREY}" stroke-width="1.5"/>')
    for n, t in enumerate(title): T(x + 32, CY + 62 + n * 40, t, 31, font=FT)
    return x



# ---- 1: geometry
x = card(0, ["A = B² − imbalance"])
S = 196
for k, (name, col) in enumerate((("B", VIOLET), ("A", CORAL))):
    px, py = x + IN + 40 + k * (S + 30), CY + 200
    o.append(f'<clipPath id="c{k}"><rect x="{px}" y="{py}" width="{S}" height="{S}"/></clipPath><rect x="{px}" y="{py}" width="{S}" height="{S}" rx="6" fill="{BG}"/>')
    for c in ((0.2, 0.4, 0.6, 0.8) if name == "B" else (0.04, 0.16, 0.36, 0.64)):
        pts = []
        for n in range(1, 81):
            u = n / 80; v = (2 * c - u) if name == "B" else c / u
            pts.append(f"{px + u * S:.1f},{py + S - v * S:.1f}")
        o.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{col}" stroke-width="3.4" stroke-linecap="round" clip-path="url(#c{k})" opacity="{0.35 + 0.65 * c ** 0.5:.2f}"/>')
    o.append(f'<path d="M{px} {py}V{py + S}H{px + S}" fill="none" stroke="{INK}" stroke-width="1.8" stroke-linecap="round"/>')
    T(px + S / 2, py + S + 30, "accuracy →", 18, SEC, "middle")
    if k == 0: o.append(f'<text transform="translate({px - 12} {py + S / 2}) rotate(-90)" text-anchor="middle" {F} font-size="18" fill="{SEC}">diversity →</text>')
    T(px + S - 12, py + 30, name, 28, col, "end", True)

# ---- 3: curriculum
x = card(1, ["A is an automatic curriculum"])
gx, gy, gw = x + IN + 40, CY + 170, 493 - 80
o.append(f'<defs><linearGradient id="lg" x1="0" x2="1"><stop offset="0" stop-color="{GREY2}"/><stop offset="1" stop-color="{CORAL}"/></linearGradient></defs>')
o.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="34" rx="17" fill="url(#lg)"/>')
T(gx, gy - 16, "hard problem", 19, SEC); T(gx + gw, gy - 16, "easy problem", 19, SEC, "end")
T(gx, gy + 70, "accuracy", 24, bold=True); T(gx + gw, gy + 70, "diversity", 24, CORAL, "end", True)
bx, by, bh = x + IN + 76, CY + 452, 120
for g, (lab, a, b) in enumerate((("hard", 0.94, 0.59), ("easy", 0.34, 0.61))):
    cx = bx + 70 + g * 200
    for k, (v, col) in enumerate(((a, CORAL), (b, VIOLET))):
        xx = cx - 52 + k * 56; h = v * bh
        o.append(f'<path d="M{xx} {by}V{by - h + 10}a10 10 0 0 1 10 -10h28a10 10 0 0 1 10 10V{by}z" fill="{col}"/>')
        T(xx + 24, by - h - 10, f"{v:.2f}", 20, anchor="middle", bold=True)
    T(cx, by + 30, lab, 20, SEC, "middle")
o.append(f'<line x1="{bx}" y1="{by}" x2="{bx + 340}" y2="{by}" stroke="{INK}" stroke-width="1.8" stroke-linecap="round"/>')

open("objectives_tldr.svg", "w").write("".join(o) + "</svg>"); print("written")
