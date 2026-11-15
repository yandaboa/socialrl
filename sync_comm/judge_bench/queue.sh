#!/bin/bash
# Run a list of candidates one after another on one GPU set.  Usage: queue.sh GPUS PORT LISTFILE     list line: MODEL|THINKMODES|EXTRA_VLLM_ARGS
B=/workspace/judge_bench
while IFS='|' read -r M T X; do
  [ -z "$M" ] && continue; case "$M" in \#*) continue;; esac
  bash $B/bench_model.sh "$M" "$1" "$2" "$T" $X
done < "$3"
echo "$(date -u +%H:%M:%S) QUEUE $3 DONE" >> $B/status.txt
