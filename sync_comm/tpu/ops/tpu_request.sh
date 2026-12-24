#!/bin/bash
# Workstation: request a TPU VM through a queued resource (free while it waits, bills from ACTIVE) and start a guard that
# deletes it MAX_H hours after it goes live, whatever else happens. See ~/docs/google-tpu-guide.md.
# Usage: tpu_request.sh NAME [ACCEL=v6e-8] [MAX_H=3] [SPOT=1]        -> request NAME-qr, VM NAME, logs in ~/tpu_watch/NAME.*
N=${1:?name}; A=${2:-v6e-8}; H=${3:-3}; SPOT=${4:-1}; Z=${ZONE:-us-east1-d}; P=${PROJECT:-weird-lab-research}; L=$HOME/tpu_watch; mkdir -p $L
out=$(gcloud compute tpus queued-resources create $N-qr --node-id=$N --project=$P --zone=$Z --accelerator-type=$A \
  --runtime-version=${RUNTIME:-v2-alpha-tpuv6e} $([ "$SPOT" = 1 ] && echo --spot) 2>&1); echo "$out" | tail -3
# on-demand v6e-8 was refused at once on Dec 16 2026 ("Insufficient capacity"); a Spot request is accepted and queued
echo "$out" | grep -q "ERROR" && { echo "request not created"; exit 1; }
setsid nohup bash "$(dirname "$(readlink -f "$0")")/tpu_guard.sh" $N $H > $L/$N.guard.log 2>&1 < /dev/null &
echo "requested $N ($A, spot=$SPOT) in $Z; guard deletes it $H h after it goes live (log $L/$N.guard.log)"
