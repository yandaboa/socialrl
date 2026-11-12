#!/bin/bash
# free-form s3 protocol on MATH-500, teams of 4: no communication vs current prompt vs objective-only prompt (s3_goal), for the base and post-trained Qwen3.5-4B
cd /workspace/sync_comm
J="s3_nocomm:math_500:2:4:6144:_n4 s3_coord_min:math_500:2:4:6144:_n4 s3_goal:math_500:2:4:6144:_n4"
TAG=q35_4b_base MODEL=Qwen/Qwen3.5-4B-Base JOBS="$J" bash run_s3_pod.sh
TAG=q35_4b_post MODEL=Qwen/Qwen3.5-4B JOBS="$J" bash run_s3_pod.sh
echo "COLLAB EVAL DONE $(date -u)" >> /workspace/sync_comm/logs/run_s3.log
