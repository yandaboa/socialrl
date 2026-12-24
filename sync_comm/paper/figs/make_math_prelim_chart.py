"""Math bar charts for the talk (preliminary): average-success vs diversity objective at step 200, held-out Polaris
(300 problems x 16 teams of 4).   python make_math_prelim_chart.py    Writes math_prelim.png and math_{messages,diversity,success}.png"""
import json, os, sys
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from chic import bars, new, save, GREY2, CORAL
R = os.path.expanduser("~/models/s3math_rl/passk16_dec9/final/")
A, P = (json.load(open(R + f"p16_{t}/polaris_test_passk.json")) for t in ("acc200", "poly200"))
pk = lambda d, k: 100 * d["pass_at_agents_by_teams"][k]["mean"]
GROUPS = {"messages": [("Messages sent", lambda d: d["messages_sent_per_agent"], "{:.1f}", 4), ("Messages read", lambda d: d["messages_read_per_agent"], "{:.1f}", 4)],
          "diversity": [("Approaches per team", lambda d: d["diversity"]["approaches_all"], "{:.1f}", 2.6), ("2+ correct approaches", lambda d: 100 * d["diversity"]["share_2plus_correct_approaches"], "{:.0f}%", 32)],
          "success": [("Solved by 1 team", lambda d: pk(d, "4"), "{:.0f}%", 100), ("Solved by 16 teams", lambda d: pk(d, "64"), "{:.0f}%", 100)]}


def panel(ax, spec):
    title, f, fmt, ymax = spec
    bars(ax, ["Average\nsuccess", "Diversity"], [f(A), f(P)], [GREY2, CORAL], ymax, fmt=fmt, title=title, width=0.56)


fig, axes = new(3, 2, w=4.6, h=4.6, top=0.92, bottom=0.12, hspace=0.62, wspace=0.18)
for c, g in enumerate(GROUPS):
    for r, spec in enumerate(GROUPS[g]): panel(axes[r][c], spec)
save(fig, os.path.join(D, "math_prelim.png"))
for g, specs in GROUPS.items():
    fig, axes = new(2, w=4.6, h=4.8, wspace=0.18)
    for ax, spec in zip(axes[0], specs): panel(ax, spec)
    save(fig, os.path.join(D, f"math_{g}.png"))
