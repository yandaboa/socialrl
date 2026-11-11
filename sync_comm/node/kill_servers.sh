#!/bin/bash
pkill -f "^/root/work/rootfs/proot"; sleep 3; pkill -9 -f "^VLLM::EngineCore"; pkill -9 -f "EngineCore"; sleep 2; echo "servers killed"
