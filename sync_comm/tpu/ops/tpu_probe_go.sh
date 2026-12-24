#!/bin/bash
# Workstation: as soon as VM NAME is live (file ~/tpu_watch/NAME.active from tpu_guard.sh), push the code, set the VM up, start the
# first probe round and keep pulling its logs into tpu/logs/NAME. Usage: tpu_probe_go.sh NAME   (log: ~/tpu_watch/NAME.go.log)
N=${1:?vm name}; Z=${ZONE:-us-east1-d}; H=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); export PATH=$HOME/.local/bin:$PATH CLOUDSDK_CORE_PROJECT=${PROJECT:-weird-lab-research}
until [ -f ~/tpu_watch/$N.active ]; do pgrep -f "[t]pu_guard.sh $N " > /dev/null || { echo "guard gone, no VM"; exit 1; }; sleep 10; done
ssh_vm() { timeout ${T:-900} gcloud compute tpus tpu-vm ssh $N --zone=$Z --command="$1" 2>&1 | grep -v -i "^warning\|Using ssh batch\|Attempting to connect\|^SSH: "; }
echo "$(date +%T) live"; for i in 1 2 3 4 5 6; do ssh_vm 'echo VM_OK' | grep -q VM_OK && break; sleep 10; done
bash $H/tpu_push.sh $N | tail -1
echo "$(date +%T) setup"; ssh_vm 'cd ~/work && bash sync_comm/tpu/vm_setup.sh train serve models > logs/setup.log 2>&1; grep -E "ENV|MODEL_|SFT_|VM_SETUP" logs/setup.log'
echo "$(date +%T) probes"; ssh_vm 'cd ~/work && nohup bash sync_comm/tpu/ops/probe_round1.sh > logs/round1.log 2>&1 < /dev/null & sleep 2; echo started'
echo "$(date +%T) pulling logs"; bash $H/tpu_pull_logs.sh $N
