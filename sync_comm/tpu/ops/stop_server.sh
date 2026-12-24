#!/bin/bash
# On the TPU VM: stop the server on PORT and wait until its process is gone (its chip is free again only then).
P=${1:?port}; pkill -f "[v]llm serve.*--port $P " 2>/dev/null
for i in $(seq 60); do pgrep -f "[v]llm serve.*--port $P " > /dev/null || { echo "stopped :$P"; exit 0; }; sleep 2; done
pkill -9 -f "[v]llm serve.*--port $P "; sleep 3; echo "killed :$P"
