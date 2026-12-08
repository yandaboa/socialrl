#!/bin/bash
# LOCAL: rebuild the summary page and export OBJECTIVES_SUMMARY.pdf / .png next to the reports.
cd "$(dirname "$(readlink -f "$0")")/.." && ${PY:-$HOME/.venvs/s3explore/bin/python} viz/build_summary.py && S=file://$PWD/viz/summary/print.html && D=$PWD && cd /tmp && \
timeout 90 google-chrome --headless=new --no-sandbox --disable-gpu --no-pdf-header-footer --virtual-time-budget=8000 --print-to-pdf=$D/OBJECTIVES_SUMMARY.pdf $S >/dev/null 2>&1; \
timeout 90 google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --window-size=1200,${H:-2620} --virtual-time-budget=8000 --screenshot=$D/OBJECTIVES_SUMMARY.png $S >/dev/null 2>&1; \
pdfinfo $D/OBJECTIVES_SUMMARY.pdf | grep Pages; ls -la $D/OBJECTIVES_SUMMARY.*
