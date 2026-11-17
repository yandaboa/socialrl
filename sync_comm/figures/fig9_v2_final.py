"""v2 run, final: eval accuracy, distinct approaches and messages sent, with the old-judge base run for reference.  python figures/fig9_v2_final.py"""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__))
INK, INK2, GRID, SURF, BLUE, VIOLET = "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb", "#2a78d6", "#6250d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 10,
                     "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left", "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
                     "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True, "legend.frameon": False, "axes.spines.top": False, "axes.spines.right": False})
def load(f):
    d = json.load(open(os.path.join(H, "data", f))); return {int(k): v for k, v in d["train"].items()}, {int(k): v for k, v in d["val"].items()}
V_tr, V_ev = load("curves_s3v2_who.json"); B_tr, B_ev = load("curves_s3base_who.json")
def sm(xs, ys, k=9):
    o = np.convolve(ys, np.ones(k) / k, mode="valid"); return xs[k // 2: k // 2 + len(o)], o
fig, axs = plt.subplots(1, 3, figsize=(14, 5.6))
for tr, ev, col, lab in ((B_tr, B_ev, VIOLET, "Base run (Qwen3-4B judge, first 8,000 chars)"), (V_tr, V_ev, BLUE, "v2 run (Qwen3.8-27B judge, strict v2, full text)")):
    xe = sorted(ev); axs[0].plot(xe, [ev[s]["acc"] for s in xe], "-o", ms=4, lw=2, color=col, label=lab)
    axs[1].plot(xe, [ev[s]["clusters"] for s in xe], "-o", ms=4, lw=2, color=col, label=lab + ": eval")
    xt = np.array(sorted(tr)); c = np.array([tr[s]["clusters"] for s in xt]); x2, y2 = sm(xt, c)
    axs[1].plot(x2, y2, lw=1.4, ls=(0, (4, 2)), color=col, label=lab.split(" (")[0] + ": training teams (9-step avg)")
    m = np.array([tr[s]["sends"] for s in xt]); axs[2].plot(xt, m, lw=0.8, alpha=0.3, color=col); x2, y2 = sm(xt, m); axs[2].plot(x2, y2, lw=2, color=col, label=lab.split(" (")[0] + ": training")
    axs[2].plot(xe, [ev[s]["sends"] for s in xe], "o", ms=4, color=col, mfc=SURF, mew=1.5, label=lab.split(" (")[0] + ": eval")
axs[0].set_title("Eval accuracy (100 held-out problems, team of 4)"); axs[0].set_xlabel("updates"); axs[0].set_ylim(0.6, 1); axs[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=1, fontsize=8)
axs[1].set_title("Distinct approaches per team (each run's own judge)"); axs[1].set_xlabel("updates / training step"); axs[1].set_ylim(0, 4); axs[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=1, fontsize=7.5)
axs[1].text(0.98, 0.03, "Judges differ: the base run's counts were\nmostly announced labels (see fig. 2).", transform=axs[1].transAxes, ha="right", va="bottom", fontsize=7.5, color=INK2)
axs[2].set_title("Messages sent per agent"); axs[2].set_xlabel("updates / training step"); axs[2].set_ylim(0, None); axs[2].legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=8)
fig.suptitle("v2 run, final: accuracy up, no gain in real diversity, communication gone", x=0.01, y=0.995, ha="left", va="top", fontsize=13, fontweight="bold", color=INK)
fig.text(0.01, 0.95, f"Qwen3.5-4B-Base, 512 agents per step, merged protocol with the 'who' prompt. v2 stopped at step {max(V_tr)} (evals through {max(V_ev)} updates); base run stopped at 160.",
         ha="left", va="top", fontsize=9, color=INK2)
fig.tight_layout(rect=(0, 0, 1, 0.9)); fig.savefig(os.path.join(H, "fig9_v2_final.png"), dpi=150); print("wrote fig9_v2_final.png")
