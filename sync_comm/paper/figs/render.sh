#!/bin/bash
# render.sh NAME W H : NAME.svg -> NAME.png at 2x, through headless Chrome
N=$1; W=$2; H=$3; D=$(cd "$(dirname "$0")" && pwd)
google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --force-device-scale-factor=2 --window-size=$W,$((H+200)) --screenshot=$D/$N.png file://$D/$N.svg > /dev/null 2>&1
~/.venvs/s3explore/bin/python -c "
from PIL import Image; im = Image.open('$D/$N.png'); im.crop((0, 0, 2*$W, 2*$H)).save('$D/$N.png'); print('$N.png', im.size, '->', (2*$W, 2*$H))"
