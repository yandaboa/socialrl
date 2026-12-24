#!/bin/bash
# LOCAL: every 10 minutes copy the logs and evaluation outputs of the runs matching PAT from the given pods into DEST.
# Usage: setsid nohup ops/seeds_sync_loop.sh "mikf mikg mikh" DEST "A_*_s[34] B*_s[34]" > LOG 2>&1 &
here=$(dirname "$(readlink -f "$0")")
while true; do for h in $1; do T=420 bash $here/rl_pull_runs.sh $h $2 "$3" 2>&1 | tail -1; done; sleep 600; done
