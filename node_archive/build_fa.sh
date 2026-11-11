#!/bin/bash
source /root/work/env.sh
cd /root/work/flash-attention
git checkout -q origin/main -b rocm_main 2>/dev/null || git checkout -q rocm_main
git log --oneline -1
export FLASH_ATTENTION_TRITON_AMD_ENABLE=TRUE
pip install --no-build-isolation --no-deps -v -e . > /root/work/logs/fa_build.log 2>&1
echo "BUILD_EXIT=$?" >> /root/work/logs/fa_build.log
