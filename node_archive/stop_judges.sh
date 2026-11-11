#!/bin/bash
kill $(pgrep -f "judge_watchdog") 2>/dev/null
for p in 8100 8101 8102 8103; do kill $(pgrep -f "port $p ") 2>/dev/null; done
sleep 15; echo "judges left: $(pgrep -fc "serve Qwen")"
