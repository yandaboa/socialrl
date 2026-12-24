"""Cartoon for the talk: a party of four identical knights fails against a flying dragon, a mixed party succeeds.
  python make_party_cartoon.py      # writes party_vs_dragon.svg (and _notext.svg); render to PNG with a browser"""
INK = "#2b2233"
S = f'stroke="{INK}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"'
S3 = f'stroke="{INK}" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"'


def face(mood, skin="#f6cfa6"):
    """head of radius 44 centred on (0, 0)"""
    o = f'<circle r="44" fill="{skin}" {S}/>'
    o += '<ellipse cx="-27" cy="12" rx="9" ry="6" fill="#f29a8e" opacity=".7"/><ellipse cx="27" cy="12" rx="9" ry="6" fill="#f29a8e" opacity=".7"/>'
    if mood == "happy":
        o += f'<path d="M-22 -2 q6 -9 12 0 M10 -2 q6 -9 12 0" fill="none" {S3}/><path d="M-10 14 q10 12 20 0" fill="#b5483f" {S3}/>'
    elif mood == "brave":
        o += f'<circle cx="-16" cy="-2" r="6" fill="{INK}"/><circle cx="16" cy="-2" r="6" fill="{INK}"/><circle cx="-14" cy="-4" r="2" fill="#fff"/><circle cx="18" cy="-4" r="2" fill="#fff"/>'
        o += f'<path d="M-26 -16 l14 5 M26 -16 l-14 5" fill="none" {S3}/><path d="M-9 17 q9 8 18 0" fill="none" {S3}/>'
    else:  # scared
        o += f'<circle cx="-16" cy="-2" r="8" fill="#fff" {S3}/><circle cx="16" cy="-2" r="8" fill="#fff" {S3}/><circle cx="-16" cy="-1" r="3" fill="{INK}"/><circle cx="16" cy="-1" r="3" fill="{INK}"/>'
        o += f'<path d="M-26 -19 l13 -5 M26 -19 l-13 -5" fill="none" {S3}/><ellipse cx="0" cy="22" rx="8" ry="10" fill="#7a2f2a" {S3}/>'
        o += '<path d="M40 -30 q7 12 0 18 q-7 -6 0 -18z" fill="#8fd3f4" stroke="#2b2233" stroke-width="2.5"/>'
    return o


def body(col, dark, soot=False):
    """torso and legs; neck at (0, 40), feet at y = 150"""
    o = f'<rect x="-26" y="118" width="20" height="32" rx="8" fill="{dark}" {S}/><rect x="6" y="118" width="20" height="32" rx="8" fill="{dark}" {S}/>'
    o += f'<path d="M-30 44 q30 -14 60 0 l12 78 q-42 14 -84 0z" fill="{col}" {S}/>'
    if soot:
        o += '<ellipse cx="-8" cy="80" rx="12" ry="8" fill="#3a3340" opacity=".55"/><ellipse cx="16" cy="100" rx="9" ry="6" fill="#3a3340" opacity=".55"/>'
    return o


def knight(mood="brave", shield_up=False, soot=False, sword_up=True):
    o = '<ellipse cx="0" cy="152" rx="62" ry="10" fill="#000" opacity=".22"/>'
    # sword (right hand)
    if sword_up:
        o += f'<g transform="translate(46 70) rotate(18)"><rect x="-5" y="-98" width="10" height="92" rx="4" fill="#dfe6ee" {S3}/><rect x="-17" y="-10" width="34" height="9" rx="4" fill="#c9962f" {S3}/><rect x="-4" y="-2" width="8" height="20" rx="3" fill="#7a5230" {S3}/></g>'
    o += body("#9aa7b8", "#6b7686", soot)
    o += f'<path d="M-30 60 h60 v10 h-60z" fill="#c9962f" {S3}/>'
    o += f'<circle cx="46" cy="78" r="11" fill="#f6cfa6" {S3}/>'
    o += f'<g>{face(mood)}</g>'
    # helmet
    o += f'<path d="M-46 -8 a46 46 0 0 1 92 0 l-10 0 q-36 -22 -72 0z" fill="#b9c4d2" {S}/><path d="M0 -52 q26 -34 40 -6 q-22 -6 -40 6z" fill="#e2574c" {S3}/>'
    if soot:
        o += '<ellipse cx="-20" cy="-30" rx="12" ry="7" fill="#3a3340" opacity=".6"/><path d="M-6 -78 q6 -12 0 -22 M10 -84 q7 -10 1 -20" fill="none" stroke="#6b6472" stroke-width="4" stroke-linecap="round" opacity=".8"/>'
    # shield (left hand)
    if shield_up:
        o += f'<g transform="translate(56 -62) rotate(24)"><path d="M-46 -40 h92 v40 q0 46 -46 68 q-46 -22 -46 -68z" fill="#3f6fd1" {S}/><path d="M0 -28 v84 M-34 -4 h68" stroke="#f2c94c" stroke-width="9" stroke-linecap="round"/></g>'
    else:
        o += f'<g transform="translate(-44 86)"><path d="M-26 -24 h52 v24 q0 26 -26 38 q-26 -12 -26 -38z" fill="#3f6fd1" {S}/><path d="M0 -16 v46 M-18 -2 h36" stroke="#f2c94c" stroke-width="6" stroke-linecap="round"/></g>'
    return o


def wizard():
    o = '<ellipse cx="0" cy="152" rx="62" ry="10" fill="#000" opacity=".22"/>'
    o += f'<g transform="translate(52 40) rotate(20)"><rect x="-5" y="-104" width="10" height="190" rx="5" fill="#8a5a33" {S3}/><circle cx="0" cy="-116" r="19" fill="#8fe3ff" {S3}/><circle cx="-6" cy="-122" r="6" fill="#fff" opacity=".9"/></g>'
    o += f'<path d="M-34 44 q34 -14 68 0 l18 106 h-104z" fill="#7b4fc9" {S}/><path d="M-6 44 l6 106 l6 -106z" fill="#5a36a0"/>'
    o += f'<path d="M-40 146 h80" stroke="#f2c94c" stroke-width="7" stroke-linecap="round"/>'
    o += f'<circle cx="44" cy="72" r="11" fill="#a9724a" {S3}/>'
    o += face("happy", "#a9724a")
    o += f'<path d="M-18 30 q18 44 36 0 q-18 10 -36 0z" fill="#f4f1ea" {S3}/>'
    o += f'<path d="M-62 -18 q62 -26 124 0 q-62 14 -124 0z" fill="#5a36a0" {S}/><path d="M-36 -24 q20 -70 62 -112 q-6 60 12 110 q-38 -10 -74 2z" fill="#7b4fc9" {S}/>'
    o += '<path d="M10 -86 l5 11 12 1 -9 8 3 12 -11 -6 -10 6 3 -12 -9 -8 12 -1z" fill="#f2c94c" stroke="#2b2233" stroke-width="2.5" stroke-linejoin="round"/>'
    return o


def healer():
    o = '<ellipse cx="0" cy="152" rx="62" ry="10" fill="#000" opacity=".22"/>'
    o += f'<g transform="translate(-52 30)"><rect x="-5" y="-70" width="10" height="190" rx="5" fill="#c9962f" {S3}/><path d="M0 -76 c-30 -30 -44 8 0 34 c44 -26 30 -64 0 -34z" fill="#ff7b93" {S3}/></g>'
    o += f'<path d="M-34 44 q34 -14 68 0 l16 106 h-100z" fill="#f7f3e8" {S}/><path d="M-9 60 h18 v-16 h0 M0 52 v44 M-16 70 h32" stroke="#e2574c" stroke-width="9" stroke-linecap="round" fill="none"/>'
    o += f'<path d="M-40 146 h80" stroke="#6fcf97" stroke-width="7" stroke-linecap="round"/>'
    o += f'<circle cx="-46" cy="80" r="11" fill="#f6cfa6" {S3}/>'
    o += f'<path d="M-52 4 a52 54 0 0 1 104 0 q4 30 -10 44 h-84 q-14 -14 -10 -44z" fill="#f7f3e8" {S}/>'
    o += face("happy", "#f6cfa6")
    o += f'<path d="M-44 -6 a44 44 0 0 1 88 0 q-44 -34 -88 0z" fill="#f7f3e8" {S3}/><circle cx="0" cy="-36" r="7" fill="#6fcf97" {S3}/>'
    return o


def archer():
    o = '<ellipse cx="0" cy="152" rx="62" ry="10" fill="#000" opacity=".22"/>'
    o += body("#4f9d69", "#7a5230")
    o += f'<path d="M-30 62 l60 30" stroke="#7a5230" stroke-width="8" stroke-linecap="round"/>'
    o += f'<path d="M-50 0 a50 52 0 0 1 100 0 q2 26 -8 40 h-84 q-10 -14 -8 -40z" fill="#3c7a51" {S}/>'
    o += face("brave", "#e8b88a")
    o += f'<path d="M-44 -6 a44 44 0 0 1 88 0 q-44 -30 -88 0z" fill="#3c7a51" {S3}/><path d="M0 -50 q10 -24 26 -18 q-14 4 -16 20z" fill="#3c7a51" {S3}/>'
    # bow held out to the right, tilted up
    o += f'<g transform="translate(64 62) rotate(-32)"><path d="M0 -74 q46 74 0 148" fill="none" stroke="#8a5a33" stroke-width="9" stroke-linecap="round"/><path d="M0 -74 L-18 0 L0 74" fill="none" stroke="#f4f1ea" stroke-width="3"/><circle cx="-12" cy="0" r="11" fill="#e8b88a" {S3}/></g>'
    return o


def dragon(mood="smug"):
    """centred on the body; faces left; about 380 wide"""
    o = ""
    # far wing
    o += f'<path d="M30 -40 q60 -150 190 -120 q-30 20 -34 52 q-30 -12 -44 14 q-30 -10 -46 18 q-30 -4 -66 36z" fill="#b8402f" {S}/>'
    # tail
    o += f'<path d="M110 40 q110 10 120 -70 q4 -24 -14 -34 q30 -6 34 30 q10 110 -130 130z" fill="#e2574c" {S}/><path d="M214 -62 l-26 -30 l40 6z" fill="#f2c94c" {S3}/>'
    # legs
    o += f'<path d="M-20 70 q-10 44 -34 52 h44 q16 -20 18 -50z" fill="#e2574c" {S}/><path d="M70 72 q0 44 -22 52 h44 q14 -22 12 -52z" fill="#e2574c" {S}/>'
    # body
    o += f'<ellipse cx="30" cy="20" rx="118" ry="84" fill="#e2574c" {S}/><ellipse cx="14" cy="44" rx="78" ry="52" fill="#f7d9a0" {S3}/>'
    o += f'<path d="M-36 30 h96 M-44 54 h112 M-30 78 h88" stroke="#e0b56c" stroke-width="4" stroke-linecap="round"/>'
    # near wing
    o += f'<path d="M60 -30 q20 -170 170 -170 q-22 28 -18 62 q-34 -6 -42 26 q-34 -4 -42 28 q-34 0 -68 54z" fill="#f08a4b" {S}/>'
    # neck + head
    o += f'<path d="M-60 -20 q-40 -30 -44 -84 l70 6 q4 40 40 56z" fill="#e2574c" {S}/>'
    o += f'<g transform="translate(-112 -128)">'
    o += f'<path d="M22 -58 l16 -44 l14 40z" fill="#f2c94c" {S3}/><path d="M56 -44 l26 -36 l2 42z" fill="#f2c94c" {S3}/>'
    o += f'<path d="M-96 6 q-8 -40 40 -46 q20 -34 70 -30 q66 6 70 62 q2 50 -60 56 h-74 q-44 0 -46 -42z" fill="#e2574c" {S}/>'
    o += f'<circle cx="-80" cy="-6" r="5" fill="{INK}"/><circle cx="-60" cy="-14" r="5" fill="{INK}"/>'
    if mood == "smug":
        o += f'<ellipse cx="14" cy="-12" rx="20" ry="22" fill="#fff" {S3}/><circle cx="8" cy="-6" r="9" fill="{INK}"/><circle cx="5" cy="-10" r="3" fill="#fff"/><path d="M-8 -40 l48 10" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
        o += f'<path d="M-86 22 q50 26 104 4" fill="none" {S}/><path d="M-58 30 l8 16 l8 -13 M-20 34 l8 16 l8 -15" fill="#fff" {S3}/>'
    else:  # worried
        o += f'<ellipse cx="14" cy="-12" rx="22" ry="24" fill="#fff" {S3}/><circle cx="12" cy="-10" r="6" fill="{INK}"/><path d="M-8 -48 l46 -10" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
        o += f'<path d="M-82 30 q16 -16 32 0 q16 16 32 0 q16 -16 32 0" fill="none" {S}/>'
        o += '<path d="M56 -40 q10 16 0 26 q-10 -10 0 -26z M74 -14 q8 13 0 21 q-8 -8 0 -21z" fill="#8fd3f4" stroke="#2b2233" stroke-width="2.5"/>'
    o += '</g>'
    return o


def flame(length=300, width=90):
    """from the origin along -x... drawn pointing left-down; rotate at the call site. Tip at the origin, spreading to x = -length."""
    L, W = length, width
    o = f'<path d="M0 0 Q{-L*.4} {-W*.9} {-L} {-W*.7} Q{-L*.8} {-W*.3} {-L*1.08} 0 Q{-L*.8} {W*.3} {-L} {W*.7} Q{-L*.4} {W*.9} 0 0z" fill="#f2994a" {S}/>'
    o += f'<path d="M{-L*.1} 0 Q{-L*.45} {-W*.55} {-L*.86} {-W*.36} Q{-L*.7} 0 {-L*.86} {W*.36} Q{-L*.45} {W*.55} {-L*.1} 0z" fill="#f2c94c"/>'
    o += f'<path d="M{-L*.25} 0 Q{-L*.5} {-W*.25} {-L*.7} 0 Q{-L*.5} {W*.25} {-L*.25} 0z" fill="#fff6d6"/>'
    return o


def star(x, y, r, fill="#fff6d6"):
    return f'<path transform="translate({x} {y}) scale({r})" d="M0 -1 L.25 -.25 L1 0 L.25 .25 L0 1 L-.25 .25 L-1 0 L-.25 -.25z" fill="{fill}"/>'


def scene_bg(w, h, sky1, sky2, ground, cid):
    o = f'<defs><linearGradient id="g{cid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky1}"/><stop offset="1" stop-color="{sky2}"/></linearGradient><clipPath id="c{cid}"><rect width="{w}" height="{h}" rx="28"/></clipPath></defs>'
    o += f'<g clip-path="url(#c{cid})"><rect width="{w}" height="{h}" fill="url(#g{cid})"/>'
    # distant mountains and a castle silhouette
    o += f'<path d="M0 {h-150} l90 -120 l70 80 l110 -170 l120 150 l90 -90 l110 130 l100 -110 l90 100 V{h} H0z" fill="#000" opacity=".13"/>'
    o += f'<path d="M0 {h-110} q{w/2} -50 {w} 0 V{h} H0z" fill="{ground}"/>'
    o += f'<path d="M0 {h-110} q{w/2} -50 {w} 0" fill="none" stroke="#000" stroke-opacity=".18" stroke-width="6"/>'
    return o


def panel(kind, w=760, h=640):
    if kind == "same":
        o = scene_bg(w, h, "#5b5a7a", "#a9a3b8", "#7d8a6d", "a")
        o += star(90, 70, 7) + star(250, 40, 5) + star(400, 90, 6)
        o += f'<g transform="translate(540 190) scale(.74)">{dragon("smug")}</g>'
        o += f'<g transform="translate(398 116) rotate(-50)">{flame(390, 110)}</g>'
        for i, x in enumerate((96, 226, 356, 486)):
            y = h - 232 + (10 if i % 2 else 0)
            o += f'<g transform="translate({x} {y}) scale(.86)">{knight("scared", soot=i in (1, 2))}</g>'
        # swords fall short: little "swish" marks
        o += f'<path d="M150 {h-330} q14 -18 30 -8 M410 {h-336} q14 -18 30 -8" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".8"/>'
    else:
        o = scene_bg(w, h, "#3f6aa8", "#f3c98b", "#6fae6a", "b")
        o += star(80, 60, 7) + star(220, 110, 5) + star(330, 40, 6)
        o += f'<g transform="translate(540 190) scale(.74)">{dragon("worried")}</g>'
        # flame meets the raised shield
        o += f'<g transform="translate(398 116) rotate(-68)">{flame(262, 80)}</g>'
        y = h - 232
        o += f'<g transform="translate(250 {y+4}) scale(.86)">{knight("brave", shield_up=True, sword_up=False)}</g>'
        o += f'<g transform="translate(96 {y+14}) scale(.86)">{healer()}</g>'
        o += f'<g transform="translate(420 {y+10}) scale(.86)">{wizard()}</g>'
        o += f'<g transform="translate(590 {y+16}) scale(.86)">{archer()}</g>'
        # healing hearts from healer to knight
        for (hx, hy, s) in ((150, y - 70, 1.0), (186, y - 108, .8), (214, y - 62, .65)):
            o += f'<path transform="translate({hx} {hy}) scale({s})" d="M0 8 c-22 -22 -32 6 0 24 c32 -18 22 -46 0 -24z" fill="#ff7b93" stroke="#2b2233" stroke-width="3"/>'
        # ice bolt from the wizard's staff to the dragon
        o += f'<path d="M503 {y-66} L548 252" stroke="#8fe3ff" stroke-width="14" stroke-linecap="round" opacity=".95" stroke-dasharray="26 16"/><path d="M503 {y-66} L548 252" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-dasharray="26 16"/>'
        o += star(548, 246, 34, "#d9f6ff") + star(548, 246, 17, "#fff")
        # arrow from the archer
        o += f'<g transform="translate(646 {y-30}) rotate(-102)"><path d="M0 0 h150" stroke="#8a5a33" stroke-width="6" stroke-linecap="round"/><path d="M150 0 l-20 -11 v22z" fill="#dfe6ee" stroke="#2b2233" stroke-width="3" stroke-linejoin="round"/><path d="M0 0 l-14 -9 M0 0 l-14 9 M12 0 l-14 -9 M12 0 l-14 9" stroke="#e2574c" stroke-width="4" stroke-linecap="round"/></g>'
        # block sparks at the shield
        o += star(300, y - 150, 24, "#fff6d6") + star(330, y - 196, 12, "#fff6d6") + star(262, y - 190, 10, "#fff6d6")
    return o + "</g>" + f'<rect width="{w}" height="{h}" rx="28" fill="none" stroke="{INK}" stroke-width="6"/>'


def build(text=True):
    W, H = 1600, 900
    F = 'font-family="Sumana, serif"'; FT = 'font-family="Gulzar, serif"'
    o = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#fbf6ec"/>'
    top = 150 if text else 40
    if text:
        o += f'<text x="{W/2}" y="74" text-anchor="middle" {FT} font-size="50" fill="{INK}">Hard quests need more than one kind of hero</text>'
        o += f'<text x="{W/2}" y="118" text-anchor="middle" {F} font-size="27" fill="#6b6472">A team trained to be diverse still has an answer when the quest changes</text>'
    o += f'<g transform="translate(30 {top})">{panel("same")}</g><g transform="translate(810 {top})">{panel("mixed")}</g>'
    if text:
        for x, t1, t2, col in ((410, "Four of the same", "One strategy. The dragon flies, and nobody can reach it.", "#b8402f"), (1190, "A diverse party", "Shield, spell, arrow and heal: someone always has the right move.", "#2e7d4f")):
            o += f'<text x="{x}" y="{top+690}" text-anchor="middle" {FT} font-size="36" fill="{col}">{t1}</text>'
            o += f'<text x="{x}" y="{top+728}" text-anchor="middle" {F} font-size="23" fill="{INK}">{t2}</text>'
    return o + "</svg>"


if __name__ == "__main__":
    open("party_vs_dragon.svg", "w").write(build(True))
    open("party_vs_dragon_notext.svg", "w").write(build(False).replace('viewBox="0 0 1600 900" width="1600" height="900"', 'viewBox="0 0 1600 720" width="1600" height="720"'))
    print("written")
