#!/bin/bash
# kills only the judge vLLM server started from /workspace/judge_q38 (by its pid file + children)
[ -f server.pid ] || exit 0
P=$(cat server.pid); pkill -TERM -P $P 2>/dev/null; kill -TERM $P 2>/dev/null; sleep 10
pgrep -f "vllm serve .*served-model-name judge" | xargs -r kill -9 2>/dev/null; rm -f server.pid; echo killed
