#!/bin/bash
# LOCAL: the three slide figures (settings, final out-of-distribution success, success by checkpoint) as PNGs in figures/.
cd "$(dirname "$(readlink -f "$0")")/.." && ${PY:-$HOME/.venvs/s3explore/bin/python} viz/build_summary.py >/dev/null && D=$PWD && mkdir -p figures && cd /tmp && \
for f in fig1:summary_1_settings fig2:summary_2_ood_final fig3:summary_3_ood_by_checkpoint; do
  timeout 90 google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --window-size=1160,1400 --virtual-time-budget=8000 --screenshot=$D/figures/${f#*:}.png file://$D/viz/summary/${f%%:*}.html >/dev/null 2>&1
  python3 - $D/figures/${f#*:}.png <<'PY'
import sys
from PIL import Image, ImageChops
im = Image.open(sys.argv[1]).convert("RGB"); box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
m = 36; im.crop((max(0, box[0] - m), max(0, box[1] - m), min(im.width, box[2] + m), min(im.height, box[3] + m))).save(sys.argv[1]); print(sys.argv[1], Image.open(sys.argv[1]).size)
PY
done
