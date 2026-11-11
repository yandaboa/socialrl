#!/bin/bash
# Resume the original 20-step s3 coord_min run (/workspace/ckpt/s3verl, ckpt/global_step_20) with the fast recipe
# (run_verl_s3.sh defaults: streamed pieces, aiter unified attn, MTP x2, 4 judge replicas, fla conv, fused logprob).
for p in $(pgrep -f "verl[.]trainer[.]main_ppo") $(pgrep -f "run_verl_s3[.]sh"); do kill $p 2>/dev/null; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 5; rm -f /dev/shm/verl_weights_*
O=/workspace/ckpt/s3verl
cd /workspace/sync_comm/verl_s3 && OUT=$O RESUME=auto EXP=coord_min STEPS=${STEPS:-260} VAL_BEFORE=False SAVE_FREQ=${SAVE_FREQ:-20} \
  FREE_CACHE=${FREE_CACHE:-False} setsid nohup ./run_verl_s3.sh > $O/resume_$(date -u +%m%d_%H%M).log 2>&1 < /dev/null &
echo launched
