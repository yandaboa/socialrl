#!/bin/bash
# one-time: download bf16 Qwen3.8-27B and build the per-channel/per-token FP8 checkpoint
export HF_HOME=/workspace/hf_cache HF_XET_HIGH_PERFORMANCE=1
cd /workspace/judge_q38
hf download Qwen/Qwen3.8-27B > /dev/null 2>&1; echo "$(date -u) downloaded rc=$?"
S=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3.8-27B/snapshots/*/)
HIP_VISIBLE_DEVICES=0 python3 sync_comm/judge_engine/make_ptpc.py $S /workspace/judge_q38/models/Qwen3.8-27B-FP8-PTPC && echo "$(date -u) BUILD_OK"
