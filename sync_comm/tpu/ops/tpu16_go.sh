#!/bin/bash
# Workstation: bring a 16-chip VM (two hosts of 8 chips) into use the moment it is live. Spot VMs here lived 2 to 18 minutes
# on Dec 16, so nothing waits for a person. Usage: tpu16_go.sh RUN NAME [NAME ...]     (takes the first NAME whose request is ACTIVE)
#   both hosts   code, vm_setup.sh (compile caches restored from the bucket), cache_sync.sh
#   host 0       the training run RUN on its own 8 chips: 4 train (host-memory optimizer), 3 policy servers, 1 judge; resumes
#                from the bucket when RUN already has checkpoints there
#   host 1       ops/probe_round1.sh: the per-chip measurements still missing (server throughput, compiled backward, FSDP2 on TPU)
#   logs of both hosts are pulled into tpu/logs/NAME_w0 and _w1 all the time
RUN=${1:?run name}; shift; H=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); Z=${ZONE:-us-east1-d}; export PATH=$HOME/.local/bin:$PATH CLOUDSDK_CORE_PROJECT=${PROJECT:-weird-lab-research}
B=${BUCKET_ROOT:-gs://weird-lab-research-tpu-runs/yanda}
N=""; until [ -n "$N" ]; do for c in "$@"; do [ "$(gcloud compute tpus queued-resources describe $c --zone=$Z --format='value(state.state)' 2>/dev/null)" = ACTIVE ] && { N=$c; break; }; done; [ -n "$N" ] || sleep 10; done
sv() { w=$1; timeout ${T:-900} gcloud compute tpus tpu-vm ssh $N --zone=$Z --worker=$w --command="$2" 2>&1 | grep -v -i "^warning\|Using ssh batch\|Attempting to connect\|^SSH: "; }
echo "$(date +%T) $N live"; for i in 1 2 3 4 5 6 7 8; do sv all 'echo VM_OK' | grep -q VM_OK && break; sleep 8; done
WORKER=all bash $H/tpu_push.sh $N | tail -1
echo "$(date +%T) setup"; sv all "cd ~/work && CACHE_BUCKET=$B/cache bash sync_comm/tpu/vm_setup.sh train serve models > logs/setup.log 2>&1; grep -E 'ENV|MODEL_|SFT_|VM_SETUP|CACHE_' logs/setup.log; (nohup bash sync_comm/tpu/ops/cache_sync.sh $B/cache > logs/cache_sync.log 2>&1 < /dev/null &)"
echo "$(date +%T) start"; sv 1 'cd ~/work && nohup bash sync_comm/tpu/ops/probe_round1.sh > logs/round1.log 2>&1 < /dev/null & sleep 1; echo probes started on host 1'
sv 0 "cd ~/work && RUN=$RUN ${RUN_ENV:-ARM=poly_len OVERSAMPLE=16 SHARD=host SCHEDULE=lag1 VAL_BEFORE=0 INFLIGHT=32 TRAIN_CHIPS=0,1,2,3 POLICY_CHIPS=4,5,6 JUDGE_CHIP=7} BUCKET=$B/runs nohup bash sync_comm/tpu/run_rl.sh > logs/run_rl_$RUN.log 2>&1 < /dev/null & sleep 1; echo run $RUN starting on host 0"
echo "$(date +%T) pulling logs"; WORKER=1 bash $H/tpu_pull_logs.sh $N > /dev/null 2>&1 & WORKER=0 bash $H/tpu_pull_logs.sh $N
