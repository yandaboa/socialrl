#!/bin/bash
# Host side of the B300 VM setup: a persistent vLLM container with /root/work mounted from the host.
set -e
WORK=${WORK:-$HOME/work}; IMG=${IMG:-vllm/vllm-openai:v0.11.0}
mkdir -p $WORK/{logs,ckpt,models,hf_cache}
docker pull $IMG
docker rm -f polyepo 2>/dev/null || true
docker run -d --name polyepo --gpus all --ipc=host --network host --ulimit memlock=-1 --ulimit stack=67108864 \
  --entrypoint bash -v $WORK:/root/work -e HF_HOME=/root/work/hf_cache -e PYTHONUNBUFFERED=1 $IMG -c "sleep infinity"
docker exec polyepo nvidia-smi --query-gpu=name,memory.total --format=csv
