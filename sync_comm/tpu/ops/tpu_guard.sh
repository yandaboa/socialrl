#!/bin/bash
# Workstation: wait for queued resource NAME-qr to go ACTIVE, write the go-live time to ~/tpu_watch/NAME.active, then delete it
# MAX_H hours later. Also stops (and says why) if the request FAILED or was deleted by hand. ~/tpu_watch/NAME.keep_until holding
# a later epoch time postpones the delete (to extend a run on purpose).
N=${1:?name}; H=${2:-3}; Z=${ZONE:-us-east1-d}; P=${PROJECT:-weird-lab-research}; L=$HOME/tpu_watch
st() { local o; o=$(gcloud compute tpus queued-resources describe $N-qr --zone=$Z --project=$P --format="value(state.state)" 2>&1); case "$o" in *NOT_FOUND*|*"not found"*) echo NOT_FOUND;; *) echo "$o" | tail -1;; esac; }
while :; do s=$(st); echo "$(date '+%F %T') $s"
  case "$s" in ACTIVE) break;; FAILED|SUSPENDED|SUSPENDING) gcloud compute tpus queued-resources describe $N-qr --zone=$Z --project=$P --format="yaml(state)"; echo "not usable: $s"; exit 1;;
    *NOT_FOUND*|*"not found"*) echo "request is gone"; exit 0;; esac
  sleep 30; done
date +%s > $L/$N.active; end=$(( $(date +%s) + $(awk -v h=$H 'BEGIN{printf "%d", h * 3600}') ))
while :; do k=$(cat $L/$N.keep_until 2>/dev/null || echo 0); [ "$k" -gt "$end" ] && end=$k; [ $(date +%s) -ge $end ] && break
  s=$(st); case "$s" in ACTIVE) ;; *NOT_FOUND*|*"not found"*) echo "$(date '+%F %T') request is gone"; exit 0;; *) echo "$(date '+%F %T') state $s";; esac; sleep 60; done
echo "$(date '+%F %T') deadline reached: deleting $N-qr"
gcloud compute tpus queued-resources delete $N-qr --zone=$Z --project=$P --force --quiet 2>&1 | tail -2
sleep 120; echo "after delete: $(st)"
