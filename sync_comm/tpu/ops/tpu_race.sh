#!/bin/bash
# Workstation: two requests for the SAME single VM (e.g. one Spot, one on-demand). As soon as one is live the other request is
# deleted, so only one is ever kept. If both went live in the same interval the second-named (PREFER) is kept.
# Usage: tpu_race.sh NAME_A NAME_PREFER
A=${1:?}; B=${2:?}; Z=${ZONE:-us-east1-d}; P=${PROJECT:-weird-lab-research}; L=$HOME/tpu_watch
del() { echo "$(date '+%F %T') $2: deleting $1-qr"; gcloud compute tpus queued-resources delete $1-qr --zone=$Z --project=$P --force --quiet 2>&1 | tail -1; }
while :; do
  if [ -f $L/$B.active ]; then del $A "$B is live"; exit 0; fi
  if [ -f $L/$A.active ]; then del $B "$A is live"; exit 0; fi
  pgrep -f "[t]pu_guard.sh $A " > /dev/null || pgrep -f "[t]pu_guard.sh $B " > /dev/null || { echo "both guards gone"; exit 1; }
  sleep 10
done
