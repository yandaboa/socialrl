#!/bin/bash
# One arm of the trainer-mode comparison: N steps from the step-260 checkpoint.  usage: run_mode.sh TAG STEPS ENV=... ENV=...
tag=$1; steps=$2; shift 2
O=/workspace/ckpt/s3verl_mode_$tag; rm -rf $O; mkdir -p $O; cp -r /workspace/ckpt/s3verl/data $O/
bash /workspace/s3verl/gpu_sampler.sh $O/gpu_util.csv & SP=$!
cd /workspace/sync_comm/verl_s3 && env "$@" OUT=$O EXP=mode_$tag RESUME=resume_path RESUME_PATH=/workspace/ckpt/s3verl/ckpt/global_step_260 \
  STEPS=$((260 + steps)) TEST_FREQ=-1 SAVE_FREQ=-1 VAL_BEFORE=False ./run_verl_s3.sh > $O/outer.log 2>&1
kill $SP
for p in $(pgrep -f "verl[.]trainer[.]main_ppo"); do kill $p; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 10; rm -f /dev/shm/verl_weights_*
echo "$tag done $(date -u)" | tee -a /workspace/ckpt/s3verl_mode.log
