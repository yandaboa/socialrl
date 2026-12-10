"""Shared style of the paper figures: the "Modern Minimal" look of the academic-plotting skill (Orchestra Research,
AI-Research-SKILLs/20-ml-paper-writing/academic-plotting) applied to data charts.

From the skill's Modern Minimal block: Inter (titles 600, body 400), the Nord palette, thin grey lines, generous whitespace,
no decoration. From its data-chart rules: baselines in grey and our methods in colour, a distinct marker per method (readable
in greyscale), a very faint solid grid, no legend frame, a value on every bar, PDF (vector) + PNG (300 dpi), figure width =
the venue's text width. Nothing is cropped on save, so a figure is exactly as wide as asked."""
import logging, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)   # the fallback fonts have no weight 600: Inter does, and it is the one used
D = os.path.dirname(os.path.abspath(__file__))
for f in ("Inter-Regular.ttf", "Inter-SemiBold.ttf", "Inter-Italic.ttf", "Inter-SemiBoldItalic.ttf"):
    font_manager.fontManager.addfont(os.path.join(D, "fonts", f))

FULL = 6.75                 # full text width in inches (ICML; NeurIPS and ICLR are 5.5: pass w=5.5 to new())
INK = "#2E3440"             # Nord polar night: titles, values
SEC = "#6B7280"             # the skill's thin-line grey: tick labels, axis labels, notes
RULE = "#9AA3B2"            # axis line
GRID = "#D8DEE9"            # Nord snow storm: grid
SETTING = {"A": "Base Exploration", "B": "Exploration-Math"}   # the two maze settings, by their names in the paper
# arm -> (name, colour, marker). The names are the paper's symbols, set as math (italic s, upright subscript). Baselines are grey and recede, our two objectives carry the colour.
ARMS = {"start": ("SFT start", "#D8DEE9", "X"),
        "team": (r"$s^{\mathrm{3}}$", "#4C566A", "o"),
        "mean": (r"$s_{\mathrm{avg}}$", "#B0BEC5", "s"),
        "poly": (r"$s_{\mathrm{poly}}$", "#BF616A", "^"),      # Nord aurora red
        "div": (r"$s_{\mathrm{sum}}$", "#5E81AC", "D")}               # Nord frost blue

plt.rcParams.update({
    "font.family": ["Inter", "Arial", "DejaVu Sans"], "font.size": 8, "text.color": INK,
    "axes.titlesize": 8.5, "axes.titleweight": 600, "axes.titlelocation": "left", "axes.titlepad": 7, "axes.titlecolor": INK,
    "axes.labelsize": 8, "axes.labelcolor": SEC, "axes.labelpad": 4,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "xtick.color": SEC, "ytick.color": SEC,
    "xtick.major.size": 0, "ytick.major.size": 0, "xtick.major.pad": 4, "ytick.major.pad": 4,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.spines.bottom": False, "axes.edgecolor": RULE, "axes.linewidth": 0.7,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.6, "grid.linestyle": "-", "axes.axisbelow": True,
    "legend.frameon": False, "legend.fontsize": 8, "lines.linewidth": 1.7, "lines.markersize": 4,
    "mathtext.fontset": "custom", "mathtext.rm": "Inter", "mathtext.it": "Inter:italic", "mathtext.bf": "Inter:semibold", "mathtext.default": "it",
    "figure.dpi": 150, "savefig.dpi": 300, "pdf.fonttype": 42, "ps.fonttype": 42,
})


def new(ncols, nrows=1, w=FULL, h=2.8, **adj):
    fig, axes = plt.subplots(nrows, ncols, figsize=(w, h), squeeze=False)
    fig.subplots_adjust(**{**dict(left=0.07, right=0.985, top=0.84, bottom=0.16, wspace=0.3, hspace=0.6), **adj})
    return fig, axes


def baseline(ax, y=0, zorder=1.5):
    """the one axis line: the zero line of the panel"""
    ax.axhline(y, color=RULE, lw=0.9, zorder=zorder)


def save(fig, name):
    """figures/fig_<name>.pdf (for LaTeX) and .png (300 dpi)"""
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(D, f"fig_{name}.{ext}"))
    plt.close(fig); print(f"fig_{name}.pdf  fig_{name}.png")


def smooth(y, k=5):
    """centred rolling mean, window k, shrinking at the ends"""
    y = np.asarray(y, float); h = k // 2
    return np.array([y[max(0, i - h): i + h + 1].mean() for i in range(len(y))])


def handle(arm, line=True):
    name, c, m = ARMS[arm]
    return Line2D([], [], color=c if line else "none", lw=1.7, marker=m, markersize=4.5, markerfacecolor=c, markeredgecolor=INK if arm == "start" else "white",
                  markeredgewidth=0.5, label=name)


def legend(fig, arms, y=0.985, line=True, patch=False, ncol=None, **kw):
    """one frameless row of method names, centred above the panels (line + marker, marker only, or a colour patch for bars)"""
    hs = [Patch(facecolor=ARMS[a][1], edgecolor="none", label=ARMS[a][0]) for a in arms] if patch else [handle(a, line) for a in arms]
    fig.legend(handles=hs, loc="upper center", bbox_to_anchor=(0.5, y), ncol=ncol or len(arms), handlelength=1.0 if patch else 2.0 if line else 0.8, handleheight=0.8,
               columnspacing=1.8, handletextpad=0.5, borderaxespad=0, **kw)


def end_labels(ax, ends, ymax, fmt, x, sep=0.1):
    """the value each line ends at, written at the right in the line's colour. Lines that end at the same printed value share one
    label, and labels are pushed apart so that they never overlap. ends = [(value, colour), ...]"""
    ends = sorted(ends, key=lambda e: e[0]); groups = []
    for v, c in ends:
        if groups and fmt.format(v) == fmt.format(groups[-1][0][-1]): groups[-1][0].append(v); groups[-1][1].append(c)
        else: groups.append(([v], [c]))
    pos = [float(np.mean(g[0])) for g in groups]
    for i in range(1, len(pos)): pos[i] = max(pos[i], pos[i - 1] + sep * ymax)
    for i in range(len(pos) - 2, -1, -1): pos[i] = min(pos[i], pos[i + 1] - sep * ymax)
    for (vs, cs), p in zip(groups, pos):
        ax.text(x, p, fmt.format(np.mean(vs)), ha="left", va="center", fontsize=7.5, fontweight=600, color=cs[0] if len(cs) == 1 else INK, clip_on=False)


def row_label(fig, ax, text, dx=0.052):
    """the setting's name, written once at the left of a row of panels"""
    p = ax.get_position()
    fig.text(p.x0 - dx, (p.y0 + p.y1) / 2, text, rotation=90, ha="center", va="center", fontsize=9.5, fontweight=600, color=INK)
