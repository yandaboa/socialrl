#!/bin/bash
# On a 6-GPU pod, after rl_setup.sh, SKIP_CAL=1 b_prep.sh and an upload of the setting-A start to /workspace/models/sft_A
# (Dec 1 2026 evening): poly and div with ONE diversity count, the one div used on Dec 1 morning: distinct strategies COMPLETED
# WITH AN EXIT / min(4, strategies)  (DIVERSITY=strategies). The two objectives then differ only in how the count is combined:
#   poly   (share of explorers that exit) x count          div   0.5 x (anyone exits) + 0.5 x count
# Setting B (strategy = arithmetic family, 3 of them): two seeds each, from a freshly rebuilt sft_B (the morning's was not kept),
#   stopped at step 60 like the morning runs.                       GPU 0-3: B2_poly_s1, B2_poly_s2, B2_div_s1, B2_div_s2
# Setting A, 6 of 9 dead ends exits (strategy = the exit reached): the only setting-A variant in which the two counts differ (with
#   every dead end an exit they were equal in all 25,896 logged training teams). Same sft_A as the morning runs, stopped at step 50.
#   GPU 4: A6s_poly_s1 then A6s_poly_s2 (poly with the exit count)   GPU 5: evaluations of the sft_B start, then A6_div_s2
SELF=$(readlink -f "$0"); cd /workspace/sync_comm/s3_explore/ops
EB='id_a3000:comm:2:all:3000:id blocked_a3000:comm:2:all:3000:blocked sparse_a3000:comm:2:1:3000:id force_add:comm:2:all:3000:force_add:all force_mul:comm:2:all:3000:force_mul:all force_mod:comm:2:all:3000:force_mod:all'
CB='MODEL_PATH=/workspace/models/sft_B EXITS=all ALLOWANCE=3000 LR=4e-6 PROMPTS=8 MINI=4 N_VAL=16 TEST_FREQ=10 SAVE_FREQ=20 RAY_CPUS=28 SPEC_EXTRA_FILE=/workspace/specB.json STRATEGY=family DIVERSITY=strategies'
EA='sparse_a2500:comm:2:1:2500 sparse_a4000:comm:2:1:4000 dense6_a2500:comm:2:6:2500'
CA='MODEL_PATH=/workspace/models/sft_A EXITS=6 ALLOWANCE=2500 LR=4e-6 PROMPTS=8 MINI=4 N_VAL=24 TEST_FREQ=25 SAVE_FREQ=25 RAY_CPUS=24 STRATEGY=terminal DIVERSITY=strategies'
run() {      # run NAME GPU OBJECTIVE SEED B|A     (B: 120 planned steps, stopped at 60; A: 75 planned, stopped at 50; as in the morning)
  if [ $5 = B ]; then local C=$CB E=$EB N=120 S=60; else local C=$CA E=$EA N=75 S=50; fi
  (setsid nohup bash rl_run_then_eval.sh $1 $N $2 "$C DATA_SEED=$4 OBJECTIVE=$3" "$E" > /workspace/rte_$1.log 2>&1 < /dev/null &)
  (setsid nohup bash stop_at.sh $1 $2 $S "$E" > /workspace/stop_$1.log 2>&1 < /dev/null &)
}
done_wait() { until [ -f /workspace/ckpt/$1/ALL_DONE ]; do sleep 30; done; sleep 30; }
case "$1" in
  gpu4) run A6s_poly_s1 4 poly 1 A; done_wait A6s_poly_s1; run A6s_poly_s2 4 poly 2 A; exit 0;;
  gpu5) bash rl_eval.sh sft_B /workspace/models/sft_B 5 "$EB blocked_drop_a3000:drop:2:all:3000:blocked" > /workspace/evals_sft_B.log 2>&1
        run A6_div_s2 5 div 2 A; exit 0;;
esac
python3 - <<'PY'
import json
L = {"add": 2, "mod": 4, "mul": 4}
json.dump({"math": {"levels": L}, "val_splits": [["easy_blocked", "all", {"math": {"levels": L, "block": ["add"]}}]]}, open("/workspace/specB.json", "w"))
m = {"id": {"levels": L}, "blocked": {"levels": L, "block": ["add"]}}
for f in ("add", "mul", "mod"):
    m["force_" + f] = {"levels": L, "families": [f, f, f]}
json.dump(m, open("/workspace/mathB.json", "w"))
PY
run B2_poly_s1 0 poly 1 B; sleep 4
run B2_poly_s2 1 poly 2 B; sleep 4
run B2_div_s1 2 div 1 B; sleep 4
run B2_div_s2 3 div 2 B; sleep 4
(setsid nohup bash $SELF gpu4 > /workspace/gpu4.log 2>&1 < /dev/null &)
(setsid nohup bash $SELF gpu5 > /workspace/gpu5.log 2>&1 < /dev/null &)
sleep 3; cat /workspace/rte_*.log; date -u
