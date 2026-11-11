#!/bin/bash
# sample GPU busy % and VRAM used for our 4 GPUs (sysfs cards 0,8,16,24 = GPU0..3) every 0.5 s -> CSV
OUT=${1:-/workspace/s3verl/bench/gpu_util.csv}; C="0 8 16 24"
echo "t,busy0,busy1,busy2,busy3,vram0,vram1,vram2,vram3" > $OUT
while true; do
  l="$(date +%s.%N)"; for c in $C; do l="$l,$(cat /sys/class/drm/card$c/device/gpu_busy_percent)"; done
  for c in $C; do l="$l,$(( $(cat /sys/class/drm/card$c/device/mem_info_vram_used) / 1048576 ))"; done
  echo "$l" >> $OUT; sleep 0.5
done
