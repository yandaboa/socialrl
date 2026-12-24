"""Shared minimalist bar style for the talk figures: warm paper background, rounded bars, baselines in grey, the highlighted
methods in colour, a value on each bar, no axes or gridlines."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon

BG, INK, SEC = "#fbf6ec", "#2b2233", "#8b8494"
GREY, GREY2, CORAL, VIOLET = "#d9d2c5", "#bfb7a8", "#ef6f5e", "#7b5fd6"
from matplotlib import font_manager
for f in font_manager.findSystemFonts():
    if any(k in f for k in ("Gulzar", "Sumana")): font_manager.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Sumana", "font.size": 16})   # Gulzar for titles, Sumana for everything else


def bars(ax, labels, values, colors, ymax, fmt="{:.0f}", dots=None, title=None, width=0.62, vsize=22):
    """values: bar heights; dots: optional list of lists (the single runs behind each bar)"""
    ax.set_facecolor(BG); ax.set_xlim(-0.6, len(values) - 0.4); ax.set_ylim(-ymax * 0.02, ymax * 1.22)
    # rounded top corners, drawn by hand so that they stay circular whatever the axis scales are
    bb = ax.get_position(); fw, fh = ax.figure.get_size_inches()
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    rx = width * 0.2; ry = rx * ((y1 - y0) / (bb.height * fh)) / ((x1 - x0) / (bb.width * fw))
    for i, (v, c) in enumerate(zip(values, colors)):
        h = max(v, ymax * 0.012); r = min(ry, h); a, b = i - width / 2, i + width / 2
        t = np.linspace(0, np.pi / 2, 16)
        xs = np.concatenate([[a], a + rx - rx * np.cos(t), b - rx + rx * np.sin(t), [b]])
        ys = np.concatenate([[0], h - r + r * np.sin(t), h - r + r * np.cos(t), [0]])
        ax.add_patch(Polygon(np.column_stack([xs, ys]), closed=True, fc=c, ec="none", zorder=2))
        top = h
        if dots and dots[i] and len(dots[i]) > 1:
            n = len(dots[i]); xs = [i + (k - (n - 1) / 2) * 0.11 for k in range(n)]
            ax.scatter(xs, dots[i], s=20, color=INK, alpha=0.45, linewidth=0, zorder=3); top = max(h, max(dots[i]))
        ax.text(i, top + ymax * 0.035, fmt.format(v), ha="center", va="bottom", fontsize=vsize, fontweight="bold", color=INK)
    ax.plot([-0.55, len(values) - 0.45], [0, 0], color=INK, lw=1.6, solid_capstyle="round", zorder=4)
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, fontsize=16, color=INK, linespacing=0.62); ax.tick_params(axis="x", length=0, pad=10)
    ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_visible(False)
    if title: ax.set_title(title, fontsize=21, fontfamily="Gulzar", color=INK, loc="left", pad=16)


def new(ncols, nrows=1, w=5.4, h=5.0, **adj):
    fig, axes = plt.subplots(nrows, ncols, figsize=(w * ncols, h * nrows), squeeze=False); fig.patch.set_facecolor(BG)
    fig.subplots_adjust(**{**dict(left=0.03, right=0.97, top=0.84, bottom=0.22, wspace=0.12, hspace=0.45), **adj}); return fig, axes


def save(fig, out):
    fig.savefig(out, dpi=200, facecolor=BG); plt.close(fig); print(out)
