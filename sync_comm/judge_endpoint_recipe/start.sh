#!/bin/bash
# usage: start.sh TAG [env assignments passed to serve_judge.sh, e.g. MODEL=... QUANT=... MTP=...]
TAG=$1; shift; cd /workspace/judge_q38
export HF_HOME=/workspace/hf_cache NGPU=4 PORT=8100
env "$@" setsid nohup bash sync_comm/judge_engine/serve_judge.sh > logs/serve_$TAG.log 2>&1 &
echo $! > server.pid; echo "started $TAG pid $(cat server.pid)"
