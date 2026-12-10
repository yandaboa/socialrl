"""Line and scatter panels in the same style as chic.py (warm paper background, no box, one dark baseline, baselines in grey,
our methods in colour). Used for the training-dynamics and diversity-vs-generalisation figures."""
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.transforms import offset_copy
from chic import BG, INK, SEC, GREY, GREY2, CORAL, VIOLET

S3GREY = "#8b8494"      # line colour of the s³ baseline: the light bar grey is too faint for a thin line
ARM_STYLE = {"team": ("s³", S3GREY), "mean": ("Average success", GREY2), "poly": ("Polychromic", CORAL), "div": ("Sum", VIOLET)}


def smooth(y, k=5):
    """centred rolling mean, window k, shrinking at the ends"""
    y = np.asarray(y, float); h = k // 2
    return np.array([y[max(0, i - h): i + h + 1].mean() for i in range(len(y))])


def _frame(ax, xmax, ymax, xticks, yticks, title, xunit, yfmt, tpad=14):
    ax.set_facecolor(BG); ax.set_xlim(-xmax * 0.03, xmax * 1.17); ax.set_ylim(-ymax * 0.04, ymax * 1.12)
    ax.plot([-xmax * 0.02, xmax * 1.02], [0, 0], color=INK, lw=1.6, solid_capstyle="round", zorder=4, clip_on=False)
    ax.set_xticks(xticks); ax.set_xticklabels([f"{t:g}" + (f" {xunit}" if t == xticks[-1] and xunit else "") for t in xticks], fontsize=13, color=SEC)
    ax.set_yticks([]); ax.tick_params(axis="both", length=0, pad=8)
    for t in yticks:      # drawn by hand on the text baseline: Sumana sits low in its line box, so "center" lands below the value
        ax.text(-0.025, t, yfmt.format(t), transform=offset_copy(ax.get_yaxis_transform(), ax.figure, y=-4.5, units="points"), ha="right", va="baseline", fontsize=13, color=SEC)
    for sp in ax.spines.values(): sp.set_visible(False)
    if title: ax.set_title(title, fontsize=21, fontfamily="Gulzar", color=INK, loc="left", pad=tpad)


def lines(ax, series, xmax, ymax, title=None, xticks=None, yticks=None, xunit="steps", yfmt="{:g}", endfmt="{:.0f}", sep=0.125):
    """series: list of dicts {color, mean: (x, y), seeds: [(x, y), ...] (optional), marks: (x, y) (optional open circles)}.
    Thin lines = single runs, thick line = their mean, the number at the right = the mean at the last step."""
    _frame(ax, xmax, ymax, xticks if xticks is not None else [0, xmax], yticks if yticks is not None else [0, ymax], title, xunit, yfmt)
    ends = []
    for s in series:
        for x, y in s.get("seeds", []):
            ax.plot(x, y, color=s["color"], lw=1.1, alpha=0.42, solid_capstyle="round", zorder=2)
        x, y = s["mean"]
        ax.plot(x, y, color=s["color"], lw=3.4, solid_capstyle="round", solid_joinstyle="round", zorder=3)
        if s.get("marks"):
            ax.scatter(*s["marks"], s=70, facecolor=BG, edgecolor=s["color"], linewidth=2.2, zorder=5)
        ends.append((float(y[-1]), s["color"]))
    # end values: one label per group of lines that end at the same printed value, pushed apart so that labels never overlap
    ends.sort(key=lambda e: e[0]); groups = []
    for v, c in ends:
        if groups and endfmt.format(v) == endfmt.format(groups[-1][0][-1]): groups[-1][0].append(v); groups[-1][1].append(c)
        else: groups.append(([v], [c]))
    pos = [float(np.mean(g[0])) for g in groups]
    for i in range(1, len(pos)): pos[i] = max(pos[i], pos[i - 1] + sep * ymax)
    for i in range(len(pos) - 2, -1, -1): pos[i] = min(pos[i], pos[i + 1] - sep * ymax)
    for (vs, cs), p in zip(groups, pos):
        ax.text(xmax * 1.045, p, endfmt.format(np.mean(vs)), transform=offset_copy(ax.transData, ax.figure, y=-6, units="points"), ha="left", va="baseline", fontsize=17, fontweight="bold",
                color=cs[0] if len(cs) == 1 else INK, zorder=6)


def scatter(ax, points, xmax, ymax, title=None, xticks=None, yticks=None, xlabel=None, ylabel=None, yfmt="{:g}"):
    """points: list of (x, y, colour). One dot per run. ylabel is written as a small line under the title, not along the axis."""
    _frame(ax, xmax, ymax, xticks, yticks, title, None, yfmt, tpad=46)
    ax.set_xlim(-xmax * 0.05, xmax * 1.06)
    for x, y, c in points:
        ax.scatter([x], [y], s=210, color=c, edgecolor=BG, linewidth=1.6, zorder=5, clip_on=False)
    if xlabel: ax.text(0.5, -0.17, xlabel, transform=ax.transAxes, ha="center", va="top", fontsize=15, color=SEC)
    if ylabel: ax.text(0.0, 1.035, ylabel, transform=ax.transAxes, ha="left", va="bottom", fontsize=15, color=SEC)


def legend(fig, arms, y, x=0.03, gap=0.33, size=17, marker=False):
    """one row of method names with a short line (or dot) swatch in the method's colour; arms = [(label, colour), ...].
    x and y are figure fractions; the swatch size and the gap between entries are in inches, so they look the same at any figure width"""
    r = fig.canvas.get_renderer(); W = fig.get_figwidth(); sw = (0.11 if marker else 0.37) / W; tx = (0.27 if marker else 0.47) / W
    for label, c in arms:
        if marker: fig.add_artist(Line2D([x + sw], [y + 0.004], color=c, marker="o", markersize=12, lw=0))
        else: fig.add_artist(Line2D([x, x + sw], [y + 0.004, y + 0.004], color=c, lw=3.4, solid_capstyle="round"))
        t = fig.text(x + tx, y, label, transform=offset_copy(fig.transFigure, fig, y=-2, units="points"), fontsize=size, color=INK, ha="left", va="baseline")
        x += tx + t.get_window_extent(r).width / fig.bbox.width + gap / W


def row_title(fig, axes_row, text, dy=0.0):
    """big row heading with a rule under it, as in maze_AB.png"""
    p0, p1 = axes_row[0].get_position(), axes_row[-1].get_position()
    fig.text(p0.x0, p0.y1 + dy + 0.008, text, fontsize=30, fontfamily="Gulzar", color=INK, ha="left", va="bottom")
    fig.add_artist(Line2D([p0.x0, p1.x1], [p0.y1 + dy] * 2, color=INK, lw=1.4))
