#!/bin/bash
# Stop a run AND its watchdog (stop.sh alone leaves the watchdog, which would relaunch the run). Usage: kill.sh RUN [RUN...]
H=$(dirname "$(readlink -f "$0")")
for R in "$@"; do
  O=/workspace/ckpt/$R
  [ -f $O/watchdog.pid ] && { kill $(cat $O/watchdog.pid) 2>/dev/null; rm -f $O/watchdog.pid; }
  for p in /proc/[0-9]*; do [ "$(cat $p/comm 2>/dev/null)" = bash ] && grep -qz "watchdog.sh" $p/cmdline 2>/dev/null && tr '\0' ' ' < $p/cmdline | grep -q " $R " && kill ${p#/proc/} 2>/dev/null; done
  bash $H/stop.sh $R
done
