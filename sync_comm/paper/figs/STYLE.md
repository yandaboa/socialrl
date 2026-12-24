# Figure style

How the talk and paper figures in this folder are made, so that new ones match. The short version: warm paper background,
dark ink, grey for baselines, coral and violet for the methods we want the eye on, rounded shapes, almost no text.

## Setup

Fonts (both free, from Google Fonts). Install the `.ttf` files in `~/.fonts` (Linux) or the system font folder:

| Font | Files | Used for |
|---|---|---|
| Gulzar | `Gulzar-Regular.ttf` | titles and panel headings. It has one weight only, so never ask for bold |
| Sumana | `Sumana-Regular.ttf`, `Sumana-Bold.ttf` | everything else: labels, numbers, captions |

After installing, clear matplotlib's font cache if it does not pick them up (`rm -rf ~/.cache/matplotlib`).

Tools: Python with matplotlib, numpy and Pillow for charts; Google Chrome for turning SVG diagrams into PNG.
`render.sh` calls `~/.venvs/s3explore/bin/python` for the crop step: change that line to your own Python.

## Colours

| Name in `chic.py` | Hex | Use |
|---|---|---|
| `BG` | `#fbf6ec` | background of every figure (never white, never transparent) |
| `INK` | `#2b2233` | text, baselines, outlines |
| `SEC` | `#8b8494` | secondary text: axis hints, legends, small captions |
| `GREY` | `#d9d2c5` | the starting point (SFT checkpoint, base model) |
| `GREY2` | `#bfb7a8` | baselines (normal MARL, average success) |
| `CORAL` | `#ef6f5e` | the main method (polychromic / diversity / product form "A") |
| `VIOLET` | `#7b5fd6` | the second method (sum form "B") |
| card | `#fffdf8` | fill of a card on a slide-like figure, with a 1.5 px `GREY` outline |

Rules:

- A colour means the same method in every figure. Do not reuse coral or violet for anything else, and do not add a third
  accent: a new baseline is another grey.
- Text is always `INK` or `SEC`. The only coloured text is a method's name or letter, in that method's colour.

## Type

| Element | Font | Size (matplotlib pt, at dpi 200) |
|---|---|---|
| figure or row title | Gulzar | 30 |
| panel title | Gulzar | 21, left-aligned |
| value on a bar | Sumana Bold | 22 |
| bar labels | Sumana | 16 |

- Two-line bar labels need `linespacing=0.62`; Sumana's default line gap is very tall.
- Sentence case everywhere. Small capitals with letter spacing only for tiny tags such as TRAINING / TEST.

## Charts

Use `chic.py`. It sets the fonts and gives three helpers:

```python
from chic import bars, new, save, GREY, GREY2, CORAL, VIOLET

fig, axes = new(2, w=6.6, h=5.2)                   # 2 panels in a row
bars(axes[0][0],
     ["SFT\nstart", "Normal\nMARL", "Average\nsuccess", "Polychromic", "Sum"],
     [100, 50, 100, 100, 99],                      # bar heights (means)
     [GREY, GREY2, GREY2, CORAL, VIOLET],
     ymax=100,
     dots=[[100], [0, 100, 100, 0], ...],          # optional: the single runs behind each bar
     title="In distribution")
save(fig, "my_chart.png")
```

What the style is:

- No y axis, no gridlines, no box. One dark baseline under the bars.
- Rounded top corners on the bars; the value printed above each bar; small translucent dots for the individual runs.
- Bar order is fixed: starting point, baselines, then our methods. Keep it the same in every panel.
- One comparison per panel. To compare methods in two conditions, make two panels (for example "In distribution" and "Out
  of distribution") rather than pairing the conditions inside each method.
- Panels that will be compared share the same `ymax`.
- No legend when the bars are labelled. No subtitle or footnote on the figure: say it on the slide or in the caption.

`make_maze_ood_chart.py` and `make_math_prelim_chart.py` are complete examples, including a 2 × 2 layout with row titles.

## Diagrams and slide-like figures

These are hand-written SVG, produced by a small Python script and rendered with Chrome:

```bash
python make_maze_settings.py            # writes maze_settings.svg
bash render.sh maze_settings 1630 580   # name, width, height of the SVG -> maze_settings.png at 2x
```

- Start the SVG with a full-size `BG` rectangle.
- Set fonts on each text element: `font-family="Gulzar, serif"` for titles, `font-family="Sumana, serif"` otherwise.
- Round everything: `stroke-linecap="round"`, corner radius about a quarter of a shape's short side, cards at `rx="22"`.
- Lines are 1.5 to 3 px. Light structure (corridors, dividers) in `GREY`; anything the eye should find in `INK` or an accent.
- Slides are 1600 × 900 (16:9). Each card gets a title, one graphic and at most one short line.

`make_maze_settings.py` (diagram), `make_objectives_tldr.py` (three-card slide) and `make_party_cartoon.py` (cartoon) are the
examples.

## Text budget

The figures are shown while someone is talking. Before saving, remove:

- anything the speaker will say anyway (caveats, definitions, method details);
- units and axis titles that the panel title already implies;
- any second sentence.

If a number matters, it is printed on its mark. If it does not, it is not on the figure.

## Files

| File | Makes |
|---|---|
| `chic.py` | shared chart style |
| `render.sh` | SVG to PNG |
| `make_maze_ood_chart.py` | `maze_A.png`, `maze_B.png`, `maze_AB.png`, `maze_{A,B}_{id,ood}.png` |
| `make_math_prelim_chart.py` | `math_prelim.png`, `math_messages.png`, `math_diversity.png`, `math_success.png` |
| `make_maze_settings.py` | `maze_settings.png`, `maze_settings_A.png`, `maze_settings_B.png` |
| `make_objectives_tldr.py` | `objectives_tldr.png` |
| `make_party_cartoon.py` | `party_vs_dragon.png`, `party_vs_dragon_notext.png` |

Name a new script `make_<figure>.py`, write its outputs next to it, and add a row here.
