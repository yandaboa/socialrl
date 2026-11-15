"""Pareto plot: judge accuracy on real transcripts vs judging time.  Usage: python plot_frontier.py OUT_DIR PNG"""
import sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.argv, out, png = [sys.argv[0]], sys.argv[1], sys.argv[2]; import score2 as S
C = S.load(out)
ok = [k for k in C if "deepseek" not in k[0] and C[k]["ctrl_tpr"] >= 0.7 and C[k]["fail"] < 0.05]
F = S.pareto(C, key="nat_ba", keys=ok)
SURF, INK, INK2, GRID, BLUE, ORANGE, GRAY = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e0", "#2a78d6", "#eb6834", "#b9b8b2"
short = lambda k: f"{k[0].split('_', 1)[1].replace('-Instruct-2512-BF16', '').replace('-Instruct-2506', '').replace('-Instruct-2507', '')} · {k[1]}{' · think' if k[2] == 'on' else ''}"
fig, ax = plt.subplots(figsize=(10, 6.2), dpi=160); fig.patch.set_facecolor(SURF); ax.set_facecolor(SURF)
for k, c in C.items():
    if "deepseek" in k[0] or k in F: continue
    excl = k not in ok
    ax.scatter(c["sec_per_256"], c["nat_ba"], s=34, facecolor="none" if excl else GRAY, edgecolor=GRAY, linewidth=1.2, zorder=2)
fx = [C[k]["sec_per_256"] for k in F]; fy = [C[k]["nat_ba"] for k in F]
ax.step(fx + [1400], fy + [fy[-1]], where="post", color=BLUE, linewidth=2, zorder=3)
ax.scatter(fx, fy, s=64, color=BLUE, edgecolor=SURF, linewidth=2, zorder=4)
OFF = {"strict·off": (8, 6), "strict·on": (-8, -16), "cc·off27": (8, -13), "Small": (-150, 6), "Qwen3.5-4B": (-30, -16)}
def off(k):
    if k[0].endswith("Qwen3.8-27B"): return {"strict": (8, -15) if k[2] == "off" else (-150, 8), "cc": (8, -13)}[k[1]]
    if "Mistral-Small" in k[0]: return (-160, 6)
    if "Qwen3.5-4B" in k[0]: return (6, -14)
    if "gemma" in k[0]: return (8, -12)
    if "Ministral-3-14B" in k[0]: return (-118, 6)
    return (7, 5)
for k in F: ax.annotate(short(k), (C[k]["sec_per_256"], C[k]["nat_ba"]), xytext=off(k), textcoords="offset points", fontsize=8, color=INK)
cur = ("Qwen_Qwen3-4B-Instruct-2507", "rubric", "off"); cs = C[("Qwen_Qwen3-4B-Instruct-2507", "strict", "off")]["sec_per_256"]   # rubric timing was taken before the faster attention backend; strict is the same prompt length
ax.scatter([cs], [C[cur]["nat_ba"]], s=90, marker="D", color=ORANGE, edgecolor=SURF, linewidth=2, zorder=5)
ax.annotate("current training judge\n(Qwen3-4B-Instruct · rubric)", (cs, C[cur]["nat_ba"]), xytext=(-75, 24), textcoords="offset points", fontsize=8, color=INK)
for p in ("strict", "rubric"):
    k = ("deepseek-v4.1-flash_API", p, "r")
    if k in C:
        ax.scatter([C[k]["sec_per_256"]], [C[k]["nat_ba"]], s=80, marker="s", facecolor="none", edgecolor=INK, linewidth=1.6, zorder=5)
        ax.annotate(f"DeepSeek V4.1 Flash API · {p}", (C[k]["sec_per_256"], C[k]["nat_ba"]), xytext=(-150, 6) if p == "strict" else (8, -11), textcoords="offset points", fontsize=8, color=INK2)
ax.axhline(0.5, color=INK2, linewidth=1, linestyle=(0, (3, 3)), zorder=1); ax.text(10.5, 0.505, "chance", fontsize=8, color=INK2)
ax.set_xscale("log"); ax.set_xlim(10, 1500); ax.set_ylim(0.44, 0.83)
ax.set_xticks([10, 20, 50, 100, 200, 500, 1000]); ax.set_xticklabels(["10", "20", "50", "100", "200", "500", "1000"])
ax.set_xlabel("seconds to judge 256 teams on one MI355X (log scale)", color=INK2, fontsize=9)
ax.set_ylabel("balanced accuracy on real transcripts\n(same vs different computation)", color=INK2, fontsize=9)
ax.grid(True, color=GRID, linewidth=0.8, zorder=0); ax.tick_params(colors=INK2, labelsize=8)
for s in ax.spines.values(): s.set_visible(False)
ax.set_title("Diversity judges: accuracy on the base-model run's transcripts vs cost", loc="left", fontsize=11, color=INK, pad=22)
ax.text(0, 1.02, "Blue: Pareto frontier of local models (each must still split ≥70% of genuinely different methods in the constructed set). "
        "Grey: other configs; hollow = fails that check.", transform=ax.transAxes, fontsize=7.5, color=INK2)
fig.tight_layout(); fig.savefig(png, facecolor=SURF)
