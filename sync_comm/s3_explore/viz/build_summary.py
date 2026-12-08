"""One-page summary for presenting: the two settings, normal MARL vs polychromic vs diverse on the out-of-distribution tests
(final checkpoints, 192 attempts per cell), and out-of-distribution success by checkpoint (the validation run during training).
python viz/build_summary.py   ->  viz/summary/index.html (page fragment for publishing) and viz/summary/print.html (standalone)."""
import collections
import html
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "../../results")
OUT = os.path.join(HERE, "summary")
OBJ = [("start", "SFT start (no RL)"), ("team", "Normal MARL (s³ reward)"), ("poly", "Polychromic"), ("div", "Diverse")]
END = {"team": "MARL", "mean": "Mean", "poly": "Poly", "div": "Div"}
SHORT = {"start": "SFT start", "team": "Normal MARL", "mean": "Average-reward MARL", "poly": "Polychromic", "div": "Diverse"}


def final(res, run, ev):
    if not os.path.exists(f"{RES}/{res}/evals/{run}/{ev}/summary.json"):
        return None
    m = json.load(open(f"{RES}/{res}/evals/{run}/{ev}/summary.json"))["metrics"]["success"]
    return 100 * m["mean"]


def val(res, run, split, max_step, min_n=12):
    d = collections.defaultdict(list)
    if not os.path.exists(f"{RES}/{res}/ckpt/{run}/teams/val_teams.jsonl"):
        return {}
    for line in open(f"{RES}/{res}/ckpt/{run}/teams/val_teams.jsonl"):
        r = json.loads(line)
        if r["split"] == split and r["step"] <= max_step:
            d[r["step"]].append(r["success"])
    return {s: (sum(v), len(v)) for s, v in sorted(d.items()) if len(v) >= min_n}


# ------------------------------------------------------------------ mazes
def maze(exits, locks=False, fams=False, dead_fam=None):
    """The real depth-2 topology: 3 doors per junction, corridors of 10 rooms, 9 dead ends, 121 rooms."""
    st, o = 6.0, []
    pts, leaves, segs = [(0, 0)], [], []
    for j in range(3):
        a = math.radians(-90 + 120 * j); jx, jy = 10 * st * math.cos(a), 10 * st * math.sin(a)
        segs.append((0, 0, jx, jy, a)); pts += [(k * st * math.cos(a), k * st * math.sin(a)) for k in range(1, 11)]
        for i in range(3):
            b = math.radians(-90 + 120 * j + (i - 1) * 42); lx, ly = jx + 10 * st * math.cos(b), jy + 10 * st * math.sin(b)
            segs.append((jx, jy, lx, ly, b)); pts += [(jx + k * st * math.cos(b), jy + k * st * math.sin(b)) for k in range(1, 10)]; leaves.append((lx, ly, 3 * j + i))
    for x0, y0, x1, y1, _ in segs:
        o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" class="m-edge"/>')
    for x, y in pts[1:]:
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.25" class="m-room"/>')
    if locks:
        for x0, y0, x1, y1, a in segs:
            mx, my, px, py = (x0 + x1) / 2, (y0 + y1) / 2, -math.sin(a), math.cos(a)
            o.append(f'<line x1="{mx - 4.2 * px:.1f}" y1="{my - 4.2 * py:.1f}" x2="{mx + 4.2 * px:.1f}" y2="{my + 4.2 * py:.1f}" class="m-lock"/>')
    if fams:
        for j, lab in enumerate(["+ −", "mod", "×"]):
            a = math.radians(-90 + 120 * j); px, py = -math.sin(a), math.cos(a); s = -1 if j == 1 else 1      # label on the upper / outer side
            x, y = 7.6 * st * math.cos(a) + s * 15 * px, 7.6 * st * math.sin(a) + s * 15 * py
            o.append(f'<text x="{x:.1f}" y="{y + 3.5:.1f}" text-anchor="middle" class="m-fam">{lab}</text>')
    for x, y, idx in leaves:
        if idx in exits:
            o.append(f'<rect x="{x - 4.4:.1f}" y="{y - 4.4:.1f}" width="8.8" height="8.8" rx="1.6" class="m-exit"/>')
        else:
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.9" class="m-dead"/><path d="M{x - 2:.1f} {y - 2:.1f}L{x + 2:.1f} {y + 2:.1f}M{x + 2:.1f} {y - 2:.1f}L{x - 2:.1f} {y + 2:.1f}" class="m-x"/>')
    o.append('<circle cx="0" cy="0" r="4.6" class="m-start"/>')
    return '<svg viewBox="-128 -132 256 232" role="img">' + "".join(o) + "</svg>"


def fig(svg, tag, title, sub):
    return f'<figure class="mz"><span class="tag {tag.lower().split()[0]}">{tag}</span>{svg}<figcaption><b>{title}</b>{sub}</figcaption></figure>'


# ------------------------------------------------------------------ final bars
def bars(title, sub, rows, foot):
    """rows: [(key, [seed values])]. Bar = mean over seeds, rings = each seed, the numbers are printed."""
    L, W, R, rh, top = 150, 168, 130, 27, 6
    rows = [(k, [v for v in vals if v is not None]) for k, vals in rows]; rows = [r for r in rows if r[1]]
    H = top + rh * len(rows) + 18
    o = [f'<svg viewBox="0 0 {L + W + R} {H}" role="img" aria-label="{html.escape(title)}">']
    for t in (0, 50, 100):
        x = L + W * t / 100
        o.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{top + rh * len(rows)}" class="grid"/><text x="{x}" y="{H - 4}" text-anchor="middle" class="tick">{t}</text>')
    for i, (k, vals) in enumerate(rows):
        y = top + rh * i + rh / 2; mean = sum(vals) / len(vals); txt = " / ".join(f"{v:.1f}" for v in vals)
        o.append(f'<text x="{L - 8}" y="{y + 4}" text-anchor="end" class="rowlab">{SHORT[k]}</text>')
        o.append(f'<rect x="{L}" y="{y - 8}" width="{max(1.5, W * mean / 100):.1f}" height="16" rx="2.5" class="f-{k}"><title>{SHORT[k]}: {txt} (mean {mean:.1f})</title></rect>')
        if len(vals) > 1:
            for v in vals:
                o.append(f'<circle cx="{L + W * v / 100:.1f}" cy="{y}" r="3.3" class="seed"/>')
        o.append(f'<text x="{L + W * max(vals) / 100 + 8:.1f}" y="{y + 4}" class="val">{txt}</text>')
    o.append("</svg>")
    return f'<div class="panel"><h3>{title}</h3><p class="psub">{sub}</p>{"".join(o)}<p class="pfoot">{foot}</p></div>'


# ------------------------------------------------------------------ curves by checkpoint
def curves(title, sub, series, xmax, foot):
    """series: {key: [per-seed {step: (successes, n)}]}. Thick line = seeds pooled, thin lines = single seeds."""
    L, T, W, H, R, B = 34, 10, 250, 150, 62, 34
    X = lambda s: L + W * s / xmax
    Y = lambda p: T + H * (1 - p / 100)
    o = [f'<svg viewBox="0 0 {L + W + R} {T + H + B}" role="img" aria-label="{html.escape(title)}">']
    for t in (0, 25, 50, 75, 100):
        o.append(f'<line x1="{L}" y1="{Y(t)}" x2="{L + W}" y2="{Y(t)}" class="grid"/><text x="{L - 6}" y="{Y(t) + 3.5}" text-anchor="end" class="tick">{t}</text>')
    for s in range(0, xmax + 1, 10):
        o.append(f'<text x="{X(s)}" y="{T + H + 13}" text-anchor="middle" class="tick">{s}</text>')
    o.append(f'<text x="{L + W / 2}" y="{T + H + 29}" text-anchor="middle" class="tick">training step of the checkpoint</text>')
    ends = []
    for k, seeds in series.items():
        seeds = [sd for sd in seeds if sd]
        if not seeds:
            continue
        for sd in seeds:
            if len(seeds) > 1:
                o.append('<polyline class="thin s-%s" points="%s"/>' % (k, " ".join(f"{X(s):.1f},{Y(100 * a / n):.1f}" for s, (a, n) in sd.items())))
        steps = sorted({s for sd in seeds for s in sd})
        pool = {s: (sum(sd[s][0] for sd in seeds if s in sd), sum(sd[s][1] for sd in seeds if s in sd)) for s in steps}
        o.append('<polyline class="thick s-%s" points="%s"/>' % (k, " ".join(f"{X(s):.1f},{Y(100 * a / n):.1f}" for s, (a, n) in pool.items())))
        for s, (a, n) in pool.items():
            o.append(f'<circle cx="{X(s):.1f}" cy="{Y(100 * a / n):.1f}" r="3" class="pt f-{k}"><title>{SHORT[k]}, step {s}: {100 * a / n:.0f}% of {n} teams</title></circle>')
        last = steps[-1]; ends.append([Y(100 * pool[last][0] / pool[last][1]), X(last), k, 100 * pool[last][0] / pool[last][1]])
    ends.sort()
    for i in range(1, len(ends)):                      # keep the direct labels apart
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 12)
    for y, x, k, v in ends:
        o.append(f'<text x="{L + W + 7}" y="{y + 4:.1f}" class="endlab">{END[k]} {v:.0f}</text>')
    o.append("</svg>")
    return f'<div class="panel"><h3>{title}</h3><p class="psub">{sub}</p>{"".join(o)}<p class="pfoot">{foot}</p></div>'


def main():
    A, B, F, M = "s3_rl", "s3_rl_B", "s3_fair", "s3_mean"
    f = lambda res, run, ev: final(res, run, ev)
    b1 = bars("A · trained with every dead end an exit", "Tested with one exit, 4,000 tokens per explorer",
              [("start", [f(A, "sft_A", "sparse_a4000")]), ("team", [f(A, "A_team_s1", "sparse_a4000"), f(A, "A_team_s2", "sparse_a4000")]), ("mean", [f(M, "A_mean_s1", "sparse_a4000"), f(M, "A_mean_s2", "sparse_a4000")]),
               ("poly", [f(A, "A_poly_s1", "sparse_a4000"), f(A, "A_poly_s2", "sparse_a4000")]), ("div", [f(A, "A_div_s1", "sparse_a4000"), f(A, "A_div_s2", "sparse_a4000")])],
              "On the training trees: MARL 100 / 0, average-reward 100 / 100, polychromic 100 / 100, diverse 97 / 100.")
    b2 = bars("A · trained with 6 of 9 dead ends exits", "Tested with one exit, 4,000 tokens per explorer",
              [("start", [f(A, "sft_A", "sparse_a4000")]), ("team", [f(A, "A6_team_s1", "sparse_a4000")]), ("mean", [f(M, "A6_mean_s1", "sparse_a4000")]),
               ("poly", [f(F, "A6s_poly_s1", "sparse_a4000"), f(F, "A6s_poly_s2", "sparse_a4000")]), ("div", [f(A, "A6_div_s1", "sparse_a4000"), f(F, "A6_div_s2", "sparse_a4000")])],
              "On the training trees every policy scores 99.5–100.")
    b3 = bars("B · tested with no exit behind the easy family", "Trained with all exits open, 3,000 tokens per explorer",
              [("start", [f(F, "sft_B", "blocked_a3000"), f(B, "sft_B", "blocked_a3000")]), ("team", [f(M, "B_team_r1", "blocked_a3000"), f(B, "B_team_s1", "blocked_a3000")]), ("mean", [f(M, "B_mean_s1", "blocked_a3000"), f(M, "B_mean_s2", "blocked_a3000")]),
               ("poly", [f(F, "B2_poly_s1", "blocked_a3000"), f(F, "B2_poly_s2", "blocked_a3000")]),
               ("div", [f(F, "B2_div_s1", "blocked_a3000"), f(F, "B2_div_s2", "blocked_a3000"), f(B, "B_div_s1", "blocked_a3000")])],
              "On the training trees: MARL 0 / 86.5, average-reward " + " / ".join(f"{x:.1f}" for x in (f(M, "B_mean_s1", "id_a3000"), f(M, "B_mean_s2", "id_a3000")) if x is not None) + ", polychromic and diverse 100.")
    b4 = bars("B · tested with one exit", "Trained with all exits open, 3,000 tokens per explorer",
              [("start", [f(F, "sft_B", "sparse_a3000"), f(B, "sft_B", "sparse_a3000")]), ("team", [f(M, "B_team_r1", "sparse_a3000"), f(B, "B_team_s1", "sparse_a3000")]), ("mean", [f(M, "B_mean_s1", "sparse_a3000"), f(M, "B_mean_s2", "sparse_a3000")]),
               ("poly", [f(F, "B2_poly_s1", "sparse_a3000"), f(F, "B2_poly_s2", "sparse_a3000")]),
               ("div", [f(F, "B2_div_s1", "sparse_a3000"), f(F, "B2_div_s2", "sparse_a3000"), f(B, "B_div_s1", "sparse_a3000")])],
              "Same policies as the panel to the left.")
    v = lambda res, run, split, mx: val(res, run, split, mx)
    c1 = curves("A · one exit", "Trained with every dead end an exit; 2 seeds per objective, 24 teams per seed and checkpoint",
                {"team": [v(A, "A_team_s1", "sparse", 70), v(A, "A_team_s2", "sparse", 70)], "mean": [v(M, "A_mean_s1", "sparse", 70), v(M, "A_mean_s2", "sparse", 70)], "poly": [v(A, "A_poly_s1", "sparse", 70), v(A, "A_poly_s2", "sparse", 70)],
                 "div": [v(A, "A_div_s1", "sparse", 70), v(A, "A_div_s2", "sparse", 70)]}, 70,
                "Validation uses the training allowance of 2,500 tokens, where messaging uses up much of the budget, so levels are lower than in the bars above.")
    sB = lambda split: {"team": [v(M, "B_team_r1", split, 60), v(B, "B_team_s1", split, 60)], "mean": [v(M, "B_mean_s1", split, 60), v(M, "B_mean_s2", split, 60)], "poly": [v(F, "B2_poly_s1", split, 60), v(F, "B2_poly_s2", split, 60)],
                        "div": [v(F, "B2_div_s1", split, 60), v(F, "B2_div_s2", split, 60), v(B, "B_div_s1", split, 60)]}
    c2 = curves("B · no exit behind the easy family", "MARL 2 seeds, average-reward 2, polychromic 2, diverse 3; 16 teams per seed and checkpoint", sB("easy_blocked"), 60,
                "Both diversity objectives pass 90% by step 20–30. Average-reward MARL stays near its start. One normal-MARL seed stops moving at step 20; the other improves only at the last checkpoint.")
    c3 = curves("B · one exit", "Same runs", sB("sparse"), 60, "Neither normal MARL nor average-reward MARL rises above its start.")

    mA = fig(maze(set(range(9))), "Training", "Every dead end is an exit", "Any path works. Variant: 6 of the 9 are exits.") + \
        fig(maze({4}), "Test", "One exit", "8 of the 9 paths that worked in training are gone.")
    mB = fig(maze(set(range(9)), True, True), "Training", "All exits open", "Any family works; addition is the easy one.") + \
        fig(maze({3, 4, 5, 6, 7, 8}, True, True), "Test", "No exit behind the easy family", "The team must solve mod or ×.") + \
        fig(maze({7}, True, True), "Test", "One exit", "One family leads there; the team must also spread.")

    interim = "" if final(M, "B_mean_s2", "sparse_a3000") is not None else '<p class="sec" style="margin:0"><b>In progress (6:20 AM PST, Dec 2):</b> the average-reward runs in setting B finish about 7:30 AM; their bars appear then. Setting A is complete.</p>'
    page = PAGE.replace("{{interim}}", interim).replace("{{mA}}", mA).replace("{{mB}}", mB).replace("{{bars}}", b1 + b2 + b3 + b4).replace("{{curves}}", c1 + c2 + c3)
    os.makedirs(OUT, exist_ok=True)
    # three standalone figures for slides: titles only, no sub-labels (rendered to PNG by viz/export_figs.sh)
    import re
    head = '<!doctype html><html><head><meta charset="utf-8">' + PAGE[PAGE.index("<link"):PAGE.index("</style>") + 8] + \
        "<style>body{background:#fff}.wrap{max-width:1120px;padding:20px;gap:14px}h2{font-size:22px;margin:0}.panel h3,.setting h3{font-size:15px}.setting{display:flex;flex-direction:column;justify-content:space-between}</style></head><body><div class=\"wrap\">"
    plain = lambda h: re.sub(r'<p class="p(sub|foot)">.*?</p>', "", h)
    cap = lambda h: re.sub(r"</b>[^<]*</figcaption>", "</b></figcaption>", h)
    key = PAGE[PAGE.index('<div class="key">'):PAGE.index("</div>", PAGE.index('<div class="key">')) + 6]
    figs = {
        "fig1": '<h2>The two settings</h2><div class="settings"><div class="setting"><h3>Setting A · plain maze</h3><div class="mzrow" style="margin-top:8px">' + cap(mA) +
                '</div></div><div class="setting"><h3>Setting B · math-locked doors (addition and subtraction, modular arithmetic, multiplication)</h3><div class="mzrow" style="margin-top:8px">' + cap(mB) + "</div></div></div>" + key,
        "fig2": '<h2>Out-of-distribution team success (%) of the final checkpoints</h2><div class="grid4">' + plain(b1 + b2 + b3 + b4) + "</div>",
        "fig3": '<h2>Out-of-distribution team success (%) by training checkpoint</h2>' + PAGE[PAGE.index('<div class="legend">'):PAGE.index("</div>", PAGE.index('<div class="legend">')) + 6] +
                '<div class="grid3">' + plain(c1 + c2 + c3) + "</div>",
    }
    for k, body in figs.items():
        open(f"{OUT}/{k}.html", "w").write(head + body + "</div></body></html>")
    open(f"{OUT}/index.html", "w").write(page)
    open(f"{OUT}/print.html", "w").write('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}</style></head><body>' + page + "</body></html>")
    print(f"{OUT}/index.html: {len(page) / 1e3:.0f} kB")


PAGE = """<title>Diversity vs Normal MARL</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap">
<style>
/* Layout: one column that reads top to bottom as a talk would: claim, the two settings as small maps, final results, checkpoints. */
:root {
  --bg: #f6f7f9; --panel: #ffffff; --ink: #17202b; --ink-2: #4b5666; --ink-3: #7a8595; --line: #dfe3e9; --grid: #e8ebf0;
  --start: #8d97a6; --team: #0072B2; --mean: #B8479A; --poly: #D98E00; --div: #009E73; --tag-train: #e9edf3; --tag-test: #17202b; --tag-test-ink: #ffffff;
  --f-body: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif; --f-head: "Space Grotesk", "Inter", system-ui, sans-serif;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #11151b; --panel: #191f28; --ink: #e9edf3; --ink-2: #b4becc; --ink-3: #8591a2; --line: #2c3542; --grid: #262e3a;
  --start: #8d98a8; --team: #56B4E9; --mean: #E58FCB; --poly: #F0B429; --div: #2FCB9A; --tag-train: #2a3340; --tag-test: #e9edf3; --tag-test-ink: #11151b; color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #11151b; --panel: #191f28; --ink: #e9edf3; --ink-2: #b4becc; --ink-3: #8591a2; --line: #2c3542; --grid: #262e3a;
  --start: #8d98a8; --team: #56B4E9; --mean: #E58FCB; --poly: #F0B429; --div: #2FCB9A; --tag-train: #2a3340; --tag-test: #e9edf3; --tag-test-ink: #11151b; color-scheme: dark }
* { box-sizing: border-box }
body { background: var(--bg); color: var(--ink); font-family: var(--f-body); font-size: 15px; line-height: 1.5 }
.wrap { max-width: 1120px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 26px 40px; display: flex; flex-direction: column; gap: 30px }
h1 { font-family: var(--f-head); font-weight: 600; font-size: clamp(24px, 3.4vw, 34px); line-height: 1.15; letter-spacing: -0.015em; margin: 0 0 10px; text-wrap: balance; max-width: 40ch }
h2 { font-family: var(--f-head); font-weight: 600; font-size: 20px; margin: 0 0 4px; letter-spacing: -0.01em }
h3 { font-size: 14px; font-weight: 600; margin: 0 }
p { margin: 0 } .lede { color: var(--ink-2); max-width: 68ch; font-size: 16px } .sec { color: var(--ink-2); max-width: 78ch; margin-bottom: 12px }
section { min-width: 0 }
.objs { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0; border-top: 1px solid var(--line); margin-top: 16px }
.objs div { padding: 10px 14px 10px 0; min-width: 0 } .objs b { display: flex; align-items: center; gap: 7px; font-weight: 600 } .objs span { color: var(--ink-2); font-size: 13.5px; display: block }
.sw { width: 12px; height: 12px; border-radius: 3px; flex: none }
.settings { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 14px }
@media (max-width: 820px) { .settings { grid-template-columns: minmax(0, 1fr) } }
.setting { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 14px; min-width: 0 }
.setting > p { color: var(--ink-2); font-size: 13.5px; margin: 2px 0 8px }
.mzrow { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px }
.mz { margin: 0; position: relative; min-width: 0 } .mz svg { width: 100%; height: auto; display: block; max-width: 250px; margin: 0 auto }
.mz figcaption { font-size: 12.5px; color: var(--ink-2); line-height: 1.35 } .mz figcaption b { display: block; color: var(--ink); font-weight: 600 }
.tag { font-size: 10.5px; letter-spacing: 0.07em; text-transform: uppercase; font-weight: 600; padding: 2px 7px; border-radius: 4px; display: inline-block }
.tag.training { background: var(--tag-train); color: var(--ink-2) } .tag.test { background: var(--tag-test); color: var(--tag-test-ink) }
.key { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12.5px; color: var(--ink-2); margin-top: 10px } .key span { display: inline-flex; align-items: center; gap: 6px } .key svg { width: 16px; height: 16px }
.m-edge { stroke: var(--line); stroke-width: 2.6; fill: none } .m-room { fill: var(--ink-3) } .m-start { fill: var(--panel); stroke: var(--ink); stroke-width: 2 }
.m-exit { fill: var(--ink) } .m-dead { fill: var(--panel); stroke: var(--ink-3); stroke-width: 1.3 } .m-x { stroke: var(--ink-3); stroke-width: 1.1; fill: none }
.m-lock { stroke: var(--ink); stroke-width: 2.4; stroke-linecap: round } .m-fam { font: 600 13px var(--f-body); fill: var(--ink) }
.grid4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 430px), 1fr)); gap: 12px } .grid3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 12px }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; min-width: 0 } .panel svg { width: 100%; height: auto; display: block; margin-top: 6px }
.psub { color: var(--ink-3); font-size: 12.5px } .pfoot { color: var(--ink-2); font-size: 12.5px; margin-top: 4px }
svg text { font-family: var(--f-body) } .tick { font-size: 10px; fill: var(--ink-3); font-variant-numeric: tabular-nums } .grid { stroke: var(--grid); stroke-width: 1 }
.rowlab { font-size: 11.5px; fill: var(--ink) } .val { font-size: 11.5px; fill: var(--ink); font-weight: 600; font-variant-numeric: tabular-nums } .endlab { font-size: 11px; fill: var(--ink); font-weight: 600 }
.f-start { fill: var(--start) } .f-team { fill: var(--team) } .f-mean { fill: var(--mean) } .f-poly { fill: var(--poly) } .f-div { fill: var(--div) }
.s-team { stroke: var(--team) } .s-mean { stroke: var(--mean) } .s-poly { stroke: var(--poly) } .s-div { stroke: var(--div) }
.thick { fill: none; stroke-width: 2.2; stroke-linejoin: round } .thin { fill: none; stroke-width: 1; opacity: 0.38 } .pt { stroke: var(--panel); stroke-width: 1.5 }
.seed { fill: var(--panel); stroke: var(--ink); stroke-width: 1.3 }
.legend { display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 13px; color: var(--ink-2); margin-bottom: 10px } .legend span { display: inline-flex; align-items: center; gap: 7px }
.notes { color: var(--ink-2); font-size: 13.5px; max-width: 86ch; padding-left: 18px; margin: 6px 0 0 } .notes li { margin-bottom: 4px }
@page { size: 13.33in 11.4in; margin: 0.3in }
@media print { body { background: #fff } .panel, .setting, .mz { break-inside: avoid } section { break-inside: avoid } section.pb { break-before: page } .wrap { gap: 18px; padding-block: 4px; max-width: none } }
</style>

<div class="wrap">
  <header>
    <h1>When the easy paths from training disappear, normal MARL breaks. Rewarding every explorer does not fix it. Rewarding distinct strategies does.</h1>
    <p class="lede">Teams of four Qwen3-1.7B explorers, fine-tuned to coordinate (SFT), then trained with RL under four team rewards. Each policy is then tested on mazes where most of the paths that worked in training no longer lead to an exit.</p>
    <div class="objs">
      <div><b><i class="sw" style="background:var(--team)"></i>Normal MARL (s³ reward)</b><span>1 if any explorer reaches an exit.</span></div>
      <div><b><i class="sw" style="background:var(--mean)"></i>Average-reward MARL</b><span>Share of explorers that exit. Polychromic without its diversity factor.</span></div>
      <div><b><i class="sw" style="background:var(--poly)"></i>Polychromic</b><span>Share of explorers that exit × share of distinct strategies completed.</span></div>
      <div><b><i class="sw" style="background:var(--div)"></i>Diverse</b><span>½ if any explorer exits + ½ × share of distinct strategies completed.</span></div>
    </div>
    <p class="sec" style="margin:8px 0 0;font-size:13.5px">All four are multiplied by the same s³ token cost. A strategy is the exit reached (setting A) or the arithmetic family solved to get there (setting B).</p>
  </header>

  {{interim}}
  <section>
    <h2>The two settings</h2>
    <p class="sec">A tree of 121 rooms: three doors per junction, corridors of ten rooms, nine dead ends. An explorer sees only its own room and its doors, and can message teammates.</p>
    <div class="settings">
      <div class="setting"><h3>Setting A · plain maze</h3><p>Strategies differ only in where they go.</p><div class="mzrow">{{mA}}</div></div>
      <div class="setting"><h3>Setting B · math-locked doors</h3><p>Every corridor has a locked door. Each first door is signed with its family: addition and subtraction (+ −, easy), modular arithmetic (mod, medium), multiplication (×, hard).</p><div class="mzrow">{{mB}}</div></div>
    </div>
    <div class="key">
      <span><svg viewBox="0 0 16 16"><rect x="3.5" y="3.5" width="9" height="9" rx="1.6" class="m-exit"/></svg>exit</span>
      <span><svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="4.2" class="m-dead"/><path d="M5.8 5.8L10.2 10.2M10.2 5.8L5.8 10.2" class="m-x"/></svg>dead end</span>
      <span><svg viewBox="0 0 16 16"><line x1="8" y1="3" x2="8" y2="13" class="m-lock"/></svg>locked door</span>
      <span><svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="4.4" class="m-start"/></svg>start, all four explorers</span>
    </div>
  </section>

  <section class="pb">
    <h2>Out-of-distribution success of the final checkpoints</h2>
    <p class="sec">Team success (%) on 32 held-out trees × 6 sampling seeds = 192 attempts per training run. The bar is the mean over training seeds; each ring is one training seed, and the numbers list them.</p>
    <div class="grid4">{{bars}}</div>
    <ul class="notes">
      <li><b>Normal MARL</b> collapses. In setting A one explorer walks while three idle (seed 1) or nobody moves (seed 2). In setting B one seed stops moving entirely and the other keeps only multiplication.</li>
      <li><b>Average-reward MARL</b> keeps all four explorers walking, so it fixes that collapse. But the team stops spreading: it enters one first door together (distinct first doors per team fall from 2.5 to 1.0–1.5). In setting B one seed sends every explorer through addition, and scores 6.2 when addition leads nowhere, although the same policy gets through multiplication 99% of the time when forced to.</li>
      <li><b>Polychromic</b> is average reward times the share of distinct strategies completed. That one factor is the difference between 38.0 / 54.2 and 86.5 / 76.0 in setting A, and between 61.5 / 6.2 and 100.0 / 99.5 in setting B.</li>
      <li><b>Diverse</b> matches polychromic in setting B. In setting A with every dead end an exit it loses more (39.1 / 64.1): it never met a real dead end in training and loops at the first one.</li>
    </ul>
  </section>

  <section class="pb">
    <h2>Out-of-distribution success by checkpoint</h2>
    <p class="sec">Team success (%) on held-out out-of-distribution trees, measured every 10 training steps. Step 0 is the SFT start. Thick line: seeds pooled. Thin lines: single seeds.</p>
    <div class="legend"><span><i class="sw" style="background:var(--team)"></i>Normal MARL</span><span><i class="sw" style="background:var(--mean)"></i>Average-reward MARL</span><span><i class="sw" style="background:var(--poly)"></i>Polychromic</span><span><i class="sw" style="background:var(--div)"></i>Diverse</span></div>
    <div class="grid3">{{curves}}</div>
    <ul class="notes">
      <li>These points are small samples (16–48 teams each), so a single point can move by 10–20 points by chance. Read the trend, and the bars above for the levels.</li>
    </ul>
  </section>

  <section>
    <h2>What to keep in mind</h2>
    <ul class="notes">
      <li>Two training seeds per objective, except in the 6-of-9 variant, where normal MARL and average-reward MARL have one.</li>
      <li>In setting B, one normal-MARL seed (70.3 and 14.6) and one diverse seed (99.5 and 69.8) started from an earlier SFT run of the same recipe; every other setting-B run started from a rebuilt one. The two starts are shown as two rings (45.8 and 46.4 with the easy family blocked; 44.3 and 51.0 with one exit).</li>
      <li>Both diversity objectives count the same thing: distinct strategies completed with an exit. Polychromic with its original count (dead ends stood in) stayed at the start in setting B: 45.8 and 41.1.</li>
      <li>Runs are short: 50–75 steps at learning rate 4e-6, 64 teams per step.</li>
    </ul>
  </section>
</div>
"""

if __name__ == "__main__":
    main()
