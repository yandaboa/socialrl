#!/bin/bash
# LOCAL: wait until every given run's final checkpoint has been exported on the pod (ops/endgame.sh), then pull the models.
here=$(dirname "$(readlink -f "$0")")
for i in $(seq 400); do
  ok=1; for R in "$@"; do timeout 40 ssh mi355x-graph "grep -q EXPORTED /workspace/ckpt/$R/final_eval/run.log 2>/dev/null" || ok=0; done
  [ $ok = 1 ] && break; sleep 60
done
[ $ok = 1 ] && bash $here/pull_models.sh "$@" || echo "exports never appeared"
