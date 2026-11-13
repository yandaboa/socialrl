#!/bin/bash
# stop whatever s3 training run is active on this pod (watchdogs first so nothing relaunches it)
for p in $(pgrep -f "watchdog_(run|team)[.]sh") $(pgrep -f "extend_team[.]sh"); do kill $p 2>/dev/null; done
for p in $(pgrep -f "verl[.]trainer[.]main_ppo") $(pgrep -f "run_verl_s3[.]sh"); do kill $p 2>/dev/null; done
sleep 5; for p in $(pgrep -f "verl[.]trainer[.]main_ppo"); do kill -9 $p 2>/dev/null; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 8; rm -f /dev/shm/verl_weights_* /dev/shm/verl_hostshm_*
