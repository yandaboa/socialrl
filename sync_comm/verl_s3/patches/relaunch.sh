#!/bin/bash
# stop any verl s3 run and relaunch (run on the pod; pattern list avoids matching this script's own command line)
for p in $(pgrep -f "verl[.]trainer[.]main_ppo") $(pgrep -f "run_verl_s3[.]sh"); do kill $p 2>/dev/null; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 5; rm -f /dev/shm/verl_weights_*
cd /workspace/sync_comm/verl_s3 && VAL_BEFORE=${VAL_BEFORE:-True} nohup ./run_verl_s3.sh > /workspace/ckpt/s3verl_outer.log 2>&1 &
echo relaunched
