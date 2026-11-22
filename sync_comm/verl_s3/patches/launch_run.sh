#!/bin/bash
# Generic launcher: RUN=<dir under /workspace/ckpt>; settings come from that dir's run.env. First call starts, later calls resume.
# First call starts it (with the initial eval); later calls resume from the latest checkpoint.
for p in $(pgrep -f "verl[.]trainer[.]main_ppo") $(pgrep -f "run_verl_s3[.]sh"); do kill $p 2>/dev/null; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 5; rm -f /dev/shm/verl_weights_* /dev/shm/verl_hostshm_*
O=/workspace/ckpt/${RUN:?set RUN}; mkdir -p $O; [ -f $O/run.env ] && . $O/run.env   # per-node settings (e.g. export TEAM_SCORE=acc EXP=team_acc)
 [ -d $O/data ] || cp -r /workspace/ckpt/s3verl/data $O/
VB=True; [ -f $O/ckpt/latest_checkpointed_iteration.txt ] && VB=False
cd /workspace/sync_comm/verl_s3 && OUT=$O RESUME=auto EXP=${EXP:-team_loo} MODE=${MODE:-sync} STEPS=${STEPS:-150} VAL_BEFORE=$VB TEST_FREQ=10 SAVE_FREQ=${SAVE_FREQ:-10} \
  FREE_CACHE=False PIN_SHM=${PIN_SHM:-1} setsid nohup ./run_verl_s3.sh > $O/launch_$(date -u +%m%d_%H%M).log 2>&1 < /dev/null &
echo launched VAL_BEFORE=$VB
