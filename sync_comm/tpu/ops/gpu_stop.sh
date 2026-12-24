#!/bin/bash
# On the pod: stop the processes of a run started by run_rl_gpu.sh (servers, trainer, loop), by the process groups in its pids file.
# Usage: gpu_stop.sh RUN [quiet]
O=$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd)/ckpt/${1:?run}; [ -f $O/pids ] || exit 0
P=$(cat $O/pids); for p in $P; do kill -TERM -- -$p 2>/dev/null; done
for i in $(seq 30); do a=0; for p in $P; do kill -0 -- -$p 2>/dev/null && a=1; done; [ $a = 0 ] && break; sleep 2; done
for p in $P; do kill -KILL -- -$p 2>/dev/null; done; : > $O/pids
# anything of this run that is not in the pids file (belt and braces): processes whose command line names the run directory
for p in $(pgrep -f "[-]-(run|io) $O(/io)? " ); do kill -KILL $p 2>/dev/null; done; rm -rf /dev/shm/${1}_weights.tmp; sleep 3
[ "${2:-}" = quiet ] || echo "stopped $1"
