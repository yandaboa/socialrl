# style.py: the house style of /home/yandabao/socialrl/style.MD (section 2), plus this paper's method names and colours.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9, "axes.titlesize": 9.5, "axes.titleweight": "bold",
    "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 7, "legend.frameon": False,
    "figure.dpi": 300, "savefig.dpi": 300, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "pdf.fonttype": 42,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.2, "grid.linestyle": "-",
    "axes.axisbelow": True, "lines.linewidth": 1.3,
})
FIG_SINGLE = (3.25, 2.3)   # ICML single column width
FIG_FULL = (6.75, 2.3)     # ICML full width (use for wide grouped bars, >=15 bars)

# One colour per method, the same in every figure, taken in order from the guide's colourblind-safe set.
# key -> (label, colour, marker used only in the scatter)
METHODS = {
    "start": ("SFT start", "#7A8791", "X"),              # grey: the checkpoint every run starts from
    "s3":    (r"$s^3$", "#0B5A94", "o"),                 # blue
    "avg":   (r"$s_{\mathrm{avg}}$", "#2A9D8F", "s"),    # teal
    "poly":  (r"$s_{\mathrm{poly}}$", "#E69F00", "^"),   # orange
    "sum":   (r"$s_{\mathrm{sum}}$", "#C0392B", "D"),    # red
}
# maze setting -> (name in the paper, name in file names)
SETTING = {"A": ("Base Exploration", "base_exploration"), "B": ("Exploration-Math", "exploration_math")}
