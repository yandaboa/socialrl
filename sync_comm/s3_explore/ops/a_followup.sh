#!/bin/bash
# On the setting-A pod: use GPUs as they free up for (1) the looser-allowance sparse evaluation of each finished arm and
# (2) a second training seed of each arm (75 steps, to fit the deadline), so the setting-A comparison does not rest on one run.
#   GPU 3: after the SFT-baseline evaluations -> A_team_s2
#   GPU 0: after A_team_s1 -> its extra evaluation -> A_poly_s2          GPU 1: after A_poly_s1 -> extra evaluation -> A_div_s2
#   GPU 2: after A_div_s1 -> extra evaluation
cd /workspace/sync_comm/s3_explore/ops
C='MODEL_PATH=/workspace/models/sft_A EXITS=all ALLOWANCE=2500 LR=4e-6 PROMPTS=8 MINI=4 N_VAL=24 TEST_FREQ=10 SAVE_FREQ=25 DATA_SEED=2 RAY_CPUS=24'
E='sparse_a2500:comm:2:1:2500 sparse_a4000:comm:2:1:4000 dense_a2500:comm:2:all:2500'
X='sparse_a4000:comm:2:1:4000'
# A_team_s2 was started on GPU 3 by the first version of this script; it is stopped at step 75 like the other second-seed runs.
( bash stop_at.sh A_team_s2 3 75 "$E" > /workspace/stop_A_team_s2.log 2>&1 ) &
( until [ -f /workspace/ckpt/A_team_s1/ALL_DONE ]; do sleep 30; done; bash rl_eval.sh A_team_s1 /workspace/ckpt/A_team_s1/hf/step$(cat /workspace/ckpt/A_team_s1/ckpt/latest_checkpointed_iteration.txt) 0 "$X"; bash rl_run_then_eval.sh A_poly_s2 75 0 "$C OBJECTIVE=poly" "$E" > /workspace/rte_A_poly_s2.log 2>&1 ) &
( until [ -f /workspace/ckpt/A_poly_s1/ALL_DONE ]; do sleep 30; done; bash rl_eval.sh A_poly_s1 /workspace/ckpt/A_poly_s1/hf/step$(cat /workspace/ckpt/A_poly_s1/ckpt/latest_checkpointed_iteration.txt) 1 "$X"; bash rl_run_then_eval.sh A_div_s2 75 1 "$C OBJECTIVE=div" "$E" > /workspace/rte_A_div_s2.log 2>&1 ) &
( until [ -f /workspace/ckpt/A_div_s1/ALL_DONE ]; do sleep 30; done; bash rl_eval.sh A_div_s1 /workspace/ckpt/A_div_s1/hf/step$(cat /workspace/ckpt/A_div_s1/ckpt/latest_checkpointed_iteration.txt) 2 "$X" ) &
wait; date -u > /workspace/A_FOLLOWUP_DONE
