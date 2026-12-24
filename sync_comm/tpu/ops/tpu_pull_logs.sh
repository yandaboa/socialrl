#!/bin/bash
# Workstation: copy the logs of VM NAME (probe logs in ~/work/logs and every run's logs, without checkpoints and transcripts)
# into tpu/logs/NAME[_wK] every 45 s until the VM stops answering (a Spot VM can vanish at any moment).
# Usage: [WORKER=0] tpu_pull_logs.sh NAME
N=${1:?vm name}; Z=${ZONE:-us-east1-d}; K=${WORKER:-0}; D=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)/logs/${N}_w$K; mkdir -p $D; fails=0
while [ $fails -lt 6 ]; do
  if timeout 120 gcloud compute tpus tpu-vm ssh $N --zone=$Z --worker=$K --command='cd ~/work && tar czf /tmp/logs.tgz --exclude="logs/teams_*.jsonl" --exclude=samples --exclude=ckpt --exclude=io --exclude="*.safetensors" --exclude="*.parquet" logs runs 2>/dev/null; true' > /dev/null 2>&1 &&
     timeout 120 gcloud compute tpus tpu-vm scp $N:/tmp/logs.tgz $D/logs.tgz --zone=$Z --worker=$K > /dev/null 2>&1; then tar xzf $D/logs.tgz -C $D 2>/dev/null; fails=0; date +%T > $D/.last_pull
  else fails=$((fails + 1)); fi
  sleep 45
done
echo "stopped pulling: $N worker $K unreachable"
