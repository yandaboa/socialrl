#!/bin/bash
# LOCAL: wait for MI355X pod capacity and create the pod as soon as one node has at least MIN free GPUs (takes up to WANT).
# Usage: NAME=yanda-mi355x-8a WANT=8 MIN=4 UNTIL="2026-12-05 09:00" ops/wait_pod.sh ; prints POD_CREATED <json> or GAVE_UP.
ORL=/home/yandabao/.local/bin/orl; M=a51a27d6-43fd-430c-9d9e-1386462d336b; NAME=${NAME:?}; WANT=${WANT:-8}; MIN=${MIN:-4}
IMG=ghcr.io/yandaboa/vllm-openai-rocm@sha256:08a65c6da52f8d849251f0ae5199417badf0f383905b4546aecb13f235ad674f
dl=$(date -d "${UNTIL:?}" +%s)
while [ $(date +%s) -lt $dl ]; do
  mx=$($ORL pods capacity list --json 2>/dev/null | python3 -c "
import json,sys
try:
    d=json.load(sys.stdin); it=d if isinstance(d,list) else d.get('items') or d.get('data') or []
    print(max([i.get('maxGpuCount',0) for i in it if i.get('gpuModelId')=='$M']+[0]))
except Exception: print(0)")
  if [ "${mx:-0}" -ge $MIN ]; then
    n=$(( mx < WANT ? mx : WANT ))
    out=$($ORL pods create --name $NAME --gpu-count $n --gpu-model-id $M --image $IMG --ssh-key-ids 757f6511-513f-456a-ac63-d1f208970132 --volume-gb 800 --shm-size-gb 64 --compute-class on_demand --json 2>&1)
    if echo "$out" | grep -q '"id"'; then echo "POD_CREATED gpus=$n $(date)"; echo "$out" | head -c 1500; exit 0; fi
    echo "$(date) create with $n failed: $(echo "$out" | head -c 200)"
  fi
  sleep ${POLL:-90}
done
echo "GAVE_UP $(date)"
