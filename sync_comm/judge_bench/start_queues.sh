#!/bin/bash
B=/workspace/judge_bench; cd $B
for g in ${1:-0 1 2 3}; do RUN_TIMEOUT=3600 setsid nohup bash $B/queue.sh $g $((8200+g)) $B/q$g.list > $B/logs/queue$g.log 2>&1 < /dev/null & done
sleep 2; echo started
