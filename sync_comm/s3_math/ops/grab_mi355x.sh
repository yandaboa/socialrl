#!/bin/bash
# LOCAL: wait for an MI355X pod (ops/wait_pod.sh) and arm its hard termination at KILL_AT the moment it exists.
# Usage: NAME=yanda-mi355x-8a WANT=8 MIN=8 UNTIL="2026-12-07 02:00" KILL_AT="2026-12-07 08:00:00" ops/grab_mi355x.sh
here=$(dirname "$(readlink -f "$0")"); out=$(bash $here/wait_pod.sh); echo "$out"
id=$(echo "$out" | grep -oE '"id": *"[0-9a-f-]{36}"' | head -1 | grep -oE '[0-9a-f-]{36}')
[ -n "$id" ] && { ID=$id AT="${KILL_AT:?}" setsid nohup bash $here/hard_kill.sh > $here/../runs/kill_$id.log 2>&1 < /dev/null & echo "KILL_ARMED $id at $KILL_AT"; }
