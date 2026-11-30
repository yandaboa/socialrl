#!/bin/bash
# Stop one run (or every run with no argument) on the pod: kills every process whose environment carries GRAPH_RUN_TAG=<run>.
# Safe to call over ssh (matches on process environment, not command lines) and leaves other runs on the pod alone.
R=${1:-}
for p in /proc/[0-9]*; do
  pid=${p#/proc/}; [ "$pid" = "$$" ] && continue
  tag=$(tr '\0' '\n' < $p/environ 2>/dev/null | grep -m1 '^GRAPH_RUN_TAG=' | cut -d= -f2)
  [ -n "$tag" ] && { [ -z "$R" ] || [ "$tag" = "$R" ]; } && echo $pid
done > /tmp/stop_pids.$$
[ -s /tmp/stop_pids.$$ ] && { xargs -r kill < /tmp/stop_pids.$$ 2>/dev/null; sleep 6; xargs -r kill -9 < /tmp/stop_pids.$$ 2>/dev/null; }
echo "stopped ${R:-all runs}: $(wc -l < /tmp/stop_pids.$$) processes"; rm -f /tmp/stop_pids.$$
