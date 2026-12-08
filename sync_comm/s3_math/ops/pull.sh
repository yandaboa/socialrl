#!/bin/bash
# LOCAL: pull /workspace/runs from a pod into DEST (tar over ssh; weights are left out unless WEIGHTS=1).
# Usage: ops/pull.sh HOST DEST
H=${1:?host}; D=${2:?dest}; mkdir -p "$D"
ex="--exclude=*.safetensors --exclude=*.pt --exclude=*.bin"; [ "${WEIGHTS:-0}" = 1 ] && ex=""
timeout ${T:-900} ssh -o ConnectTimeout=30 $H "cd /workspace/runs && tar czf - $ex ." | tar xzf - -C "$D" && echo "PULLED $(du -sh "$D" | cut -f1)"
