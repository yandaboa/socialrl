#!/bin/bash
# Usage: stop_exp.sh EXP  -- stops the watchdog(s), driver and ray cluster of one experiment
EXP=$1
for p in $(pgrep -f "watchdog(_fast)?.sh ${EXP}"); do kill $p; done
for p in $(pgrep -f "experiment_name=${EXP}( |$)"); do kill $p; done
sleep 15
for p in $(pgrep -f "ray_${EXP}"); do kill $(pstree -p $p | grep -o "([0-9]*)" | tr -d "()") 2>/dev/null; done
sleep 10
for p in $(pgrep -f "ray_${EXP}"); do kill -9 $(pstree -p $p | grep -o "([0-9]*)" | tr -d "()") 2>/dev/null; done
echo "remaining: $(pgrep -fc "ray_${EXP}") $(pgrep -fc "experiment_name=${EXP}")"
