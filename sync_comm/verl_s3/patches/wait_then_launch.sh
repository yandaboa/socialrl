#!/bin/bash
# poll mi355x-4 every 2 min (fresh ssh each time); when all GPUs show 0% use and 0% VRAM for 15 min, launch the resume
idle=0
while true; do
  s=$(ssh -o ConnectTimeout=30 -o BatchMode=yes mi355x-4 'rocm-smi --showuse --showmemuse 2>/dev/null | grep -E "GPU use|VRAM%" | grep -oE "[0-9]+$" | paste -sd+ | bc' 2>/dev/null)
  if [ -z "$s" ]; then echo "$(date -u +%H:%M) ssh failed"; sleep 120; continue; fi
  if [ "$s" = "0" ]; then idle=$((idle+2)); else idle=0; fi
  echo "$(date -u +%H:%M) usage_sum=$s idle_min=$idle"
  if [ $idle -ge 16 ]; then break; fi
  sleep 120
done
ssh mi355x-4 'bash /workspace/s3verl/launch_resume.sh'
echo "$(date -u +%H:%M) LAUNCHED"
