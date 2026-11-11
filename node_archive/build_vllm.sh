#!/bin/bash
source /root/work/env.sh
cd /root/work/vllm
export MAX_JOBS=96 CMAKE_BUILD_PARALLEL_LEVEL=96 HIPCXX=$R/bin/amdclang++ CMAKE_HIP_COMPILER=$R/bin/amdclang++
pip install --no-build-isolation --no-deps -v -e . > /root/work/logs/vllm_build.log 2>&1
echo "BUILD_EXIT=$?" >> /root/work/logs/vllm_build.log
