#!/bin/bash
source /root/work/env.sh; cd /root/work/run; D=/root/work/diag
(source /root/work/aiter_build/aiter_env.sh; for i in 1 2 3; do HIP_VISIBLE_DEVICES=1 EAGER=1 VLLM_ROCM_USE_AITER=1 timeout 2400 python gen.py $D/hf500 $D/gen_aiter_eager.pkl > $D/gen_aiter_eager.log 2>&1; [ -f $D/gen_aiter_eager.pkl ] && break; done)
HIP_VISIBLE_DEVICES=0 ATTN=triton timeout 3000 python score.py $D/hf500 $D/gen_cg.pkl $D/gen_aiter_eager.pkl > $D/score_iso.txt 2>&1
