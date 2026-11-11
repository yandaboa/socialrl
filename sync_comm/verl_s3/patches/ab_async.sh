#!/bin/bash
# A/B: 4 steps from the step-260 checkpoint each; A = current recipe, B = early old-log-probs + pinned weight transfer.
run_arm() {  # $1 = tag, rest = env assignments
  tag=$1; shift
  O=/workspace/ckpt/s3verl_ab_$tag; rm -rf $O; mkdir -p $O; cp -r /workspace/ckpt/s3verl/data $O/
  bash /workspace/s3verl/gpu_sampler.sh $O/gpu_util.csv & SP=$!
  cd /workspace/sync_comm/verl_s3 && env "$@" OUT=$O EXP=ab_$tag RESUME=resume_path RESUME_PATH=/workspace/ckpt/s3verl/ckpt/global_step_260 \
    STEPS=264 TEST_FREQ=-1 SAVE_FREQ=-1 VAL_BEFORE=False FREE_CACHE=False ./run_verl_s3.sh > $O/outer.log 2>&1
  kill $SP
  for p in $(pgrep -f "verl[.]trainer[.]main_ppo"); do kill $p; done
  . /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 10; rm -f /dev/shm/verl_weights_*
  echo "$tag done $(date -u)"
}
run_arm A EARLY_LOGPROB=0 PIN_SHM=0
run_arm B EARLY_LOGPROB=1 PIN_SHM=1
echo ABDONE
