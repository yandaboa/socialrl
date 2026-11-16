#!/bin/bash
# Supervised judge endpoint: restarts vLLM if it exits. Start: ./serve_forever.sh start | stop | status
cd /workspace/judge_q38
export HF_HOME=/workspace/hf_cache NGPU=4 PORT=8100 MODEL=/workspace/judge_q38/models/Qwen3.8-27B-FP8-PTPC
case "$1" in
  start)
    [ -f supervisor.pid ] && kill -0 $(cat supervisor.pid) 2>/dev/null && { echo "already running"; exit 0; }
    setsid bash -c "while true; do echo \"\$(date -u) starting vllm\" >> logs/supervisor.log; bash sync_comm/judge_engine/serve_judge.sh >> logs/serve.log 2>&1; echo \"\$(date -u) vllm exited rc=\$?\" >> logs/supervisor.log; sleep 15; done" < /dev/null > /dev/null 2>&1 &
    echo $! > supervisor.pid; echo "started supervisor $(cat supervisor.pid)";;
  stop)
    [ -f supervisor.pid ] && { kill -TERM -- -$(cat supervisor.pid) 2>/dev/null; sleep 10; kill -KILL -- -$(cat supervisor.pid) 2>/dev/null; rm -f supervisor.pid; echo stopped; } || echo "not running";;
  status)
    [ -f supervisor.pid ] && kill -0 $(cat supervisor.pid) 2>/dev/null && echo "supervisor up" || echo "supervisor down"
    curl -sf localhost:$PORT/v1/models >/dev/null && echo "endpoint ready" || echo "endpoint not ready"; tail -3 logs/supervisor.log;;
esac
