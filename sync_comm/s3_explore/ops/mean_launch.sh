#!/bin/bash
# On a 6-GPU pod, after rl_setup.sh and uploads of the two starts to /workspace/models/sft_A and /workspace/models/sft_B (the
# rebuilt sft_B that the Dec 1 evening runs started from). Dec 2 2026 morning: the average-reward ablation.
#   mean   (share of explorers that exit) x token discount
# is the s3 reward with the team average in place of the maximum, and it is poly without its diversity factor. So
#   team vs mean  isolates "pay every explorer"          mean vs poly  isolates the diversity term
# Same settings, steps and evaluations as the runs it is compared with.
#   GPU 0, 1: B_mean_s1, B_mean_s2 (stopped at step 60)      GPU 2: B_team_r1, normal MARL from the same rebuilt start (the Dec 1
#   normal-MARL run started from an earlier SFT run)         GPU 3, 4: A_mean_s1, A_mean_s2 (every dead end an exit, stopped at 75)
#   GPU 5: A6_mean_s1 (6 of 9 dead ends exits, stopped at 50)
cd /workspace/sync_comm/s3_explore/ops
EB='blocked_a3000:comm:2:all:3000:blocked sparse_a3000:comm:2:1:3000:id id_a3000:comm:2:all:3000:id force_add:comm:2:all:3000:force_add:all force_mul:comm:2:all:3000:force_mul:all force_mod:comm:2:all:3000:force_mod:all'
CB='MODEL_PATH=/workspace/models/sft_B EXITS=all ALLOWANCE=3000 LR=4e-6 PROMPTS=8 MINI=4 N_VAL=16 TEST_FREQ=10 SAVE_FREQ=20 RAY_CPUS=28 SPEC_EXTRA_FILE=/workspace/specB.json STRATEGY=family DIVERSITY=strategies'
EA='sparse_a4000:comm:2:1:4000 sparse_a2500:comm:2:1:2500 dense_a2500:comm:2:all:2500'
CA='MODEL_PATH=/workspace/models/sft_A EXITS=all ALLOWANCE=2500 LR=4e-6 PROMPTS=8 MINI=4 N_VAL=24 TEST_FREQ=10 SAVE_FREQ=25 RAY_CPUS=28 STRATEGY=terminal DIVERSITY=strategies'
E6='sparse_a4000:comm:2:1:4000 sparse_a2500:comm:2:1:2500 dense6_a2500:comm:2:6:2500'
C6='MODEL_PATH=/workspace/models/sft_A EXITS=6 ALLOWANCE=2500 LR=4e-6 PROMPTS=8 MINI=4 N_VAL=24 TEST_FREQ=25 SAVE_FREQ=25 RAY_CPUS=24 STRATEGY=terminal DIVERSITY=strategies'
run() {      # run NAME GPU OBJECTIVE SEED B|A|6     planned steps / stop step: B 120 / 60, A 100 / 75, 6-of-9 75 / 50 (the learning rate is constant)
  case $5 in B) local C=$CB E=$EB N=120 S=60;; A) local C=$CA E=$EA N=100 S=75;; 6) local C=$C6 E=$E6 N=75 S=50;; esac
  (setsid nohup bash rl_run_then_eval.sh $1 $N $2 "$C DATA_SEED=$4 OBJECTIVE=$3" "$E" > /workspace/rte_$1.log 2>&1 < /dev/null &)
  (setsid nohup bash stop_at.sh $1 $2 $S "$E" > /workspace/stop_$1.log 2>&1 < /dev/null &)
}
python3 - <<'PY'
import json
L = {"add": 2, "mod": 4, "mul": 4}
json.dump({"math": {"levels": L}, "val_splits": [["easy_blocked", "all", {"math": {"levels": L, "block": ["add"]}}]]}, open("/workspace/specB.json", "w"))
m = {"id": {"levels": L}, "blocked": {"levels": L, "block": ["add"]}}
for f in ("add", "mul", "mod"):
    m["force_" + f] = {"levels": L, "families": [f, f, f]}
json.dump(m, open("/workspace/mathB.json", "w"))
PY
run B_mean_s1 0 mean 1 B; sleep 4
run B_mean_s2 1 mean 2 B; sleep 4
run B_team_r1 2 team 1 B; sleep 4
run A_mean_s1 3 mean 1 A; sleep 4
run A_mean_s2 4 mean 2 A; sleep 4
run A6_mean_s1 5 mean 1 6
sleep 3; cat /workspace/rte_*.log; date -u
