#!/bin/bash
# Run on the LOCAL PC: pull run data from the pod every 10 minutes until the pod is gone (3 failures in a row) or 12 hours pass.
here=$(dirname "$(readlink -f "$0")"); fails=0
for i in $(seq 72); do
  if bash $here/pull_runs.sh; then fails=0; else fails=$((fails+1)); [ $fails -ge 3 ] && { echo "pod unreachable 3 times: stopping"; exit 0; }; fi
  sleep 600
done
