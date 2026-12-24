#!/bin/bash
# Workstation: keep ONE Spot probe request alive. When request BASE<k> is taken back by the service before it ever went live
# (free), delete it and queue BASE<k+1>, up to LAST. Stops as soon as one went live (tpu_probe_go.sh then runs the probes; the
# guard deletes that VM after MAX_H hours). Usage: tpu_probe_retry.sh BASE FIRST LAST [MAX_H=1.7]   (FIRST must already be requested)
B=${1:?}; K=${2:?}; LAST=${3:?}; H=${4:-1.7}; D=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); L=$HOME/tpu_watch; export PATH=$HOME/.local/bin:$PATH
while :; do N=$B$K
  while pgrep -f "[t]pu_guard.sh $N " > /dev/null; do sleep 20; done
  [ -f $L/$N.active ] && { echo "$(date '+%F %T') $N went live: done here"; exit 0; }
  echo "$(date '+%F %T') $N never went live: deleting its request"
  gcloud compute tpus queued-resources delete $N-qr --zone=${ZONE:-us-east1-d} --project=${PROJECT:-weird-lab-research} --force --quiet 2>&1 | tail -1
  K=$((K + 1)); [ $K -gt $LAST ] && { echo "gave up after $B$LAST"; exit 1; }
  bash $D/tpu_request.sh $B$K v6e-8 $H 1 | tail -1 || exit 1
  (setsid nohup bash $D/tpu_probe_go.sh $B$K > $L/$B$K.go.log 2>&1 < /dev/null &)
done
