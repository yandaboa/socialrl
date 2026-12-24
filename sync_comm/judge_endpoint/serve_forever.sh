#!/bin/bash
# The judge endpoint on the pod: one engine per GPU behind port 8000 (the port this pod's public https address forwards to; its FABRIC_HTTP_PORT=80 is wrong), restarted if it exits.
# Usage: serve_forever.sh start | stop | status      (does not survive a container restart: run start again)
# env: MODEL (default the per-channel FP8 27B)  NGPU=2  PORT=8000  MAXLEN=65536
cd /workspace/judge; export NGPU=${NGPU:-2} PORT=${PORT:-8000} MODEL=${MODEL:-/workspace/judge/models/Qwen3.8-27B-FP8-PTPC} MAXLEN=${MAXLEN:-65536}
alive() { [ -f supervisor.pid ] && kill -0 $(cat supervisor.pid) 2>/dev/null; }
case "$1" in
  start) alive && { echo "already running"; exit 0; }
    setsid bash -c 'while true; do echo "$(date -u) starting vllm" >> logs/supervisor.log; bash serve_judge.sh >> logs/serve.log 2>&1; echo "$(date -u) vllm exited rc=$?" >> logs/supervisor.log; sleep 15; done' < /dev/null > /dev/null 2>&1 &
    echo $! > supervisor.pid; echo "started supervisor $(cat supervisor.pid)";;
  stop) [ -f supervisor.pid ] && { kill -TERM -- -$(cat supervisor.pid) 2>/dev/null; sleep 10; kill -KILL -- -$(cat supervisor.pid) 2>/dev/null; rm -f supervisor.pid; echo stopped; } || echo "not running";;
  status) alive && echo "supervisor up" || echo "supervisor down"
    curl -sf -m 5 localhost:$PORT/v1/models > /dev/null && echo "endpoint ready" || echo "endpoint not ready"; tail -3 logs/supervisor.log;;
esac
