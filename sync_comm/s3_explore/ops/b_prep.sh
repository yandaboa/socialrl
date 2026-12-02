#!/bin/bash
# On the pod (setting B), after rl_setup.sh: build the math-gated team demonstrations, fine-tune the base model on them (GPU 0), then
# measure how often the fine-tuned policy gets an explorer through a branch of each arithmetic family at each difficulty level
# (three servers, GPUs 1-3 while... GPU 0 is free again after SFT; calibration uses GPUs 0-2).
# Output: /workspace/models/sft_B (checkpoint), /workspace/evals/cal/<family>_<level>/summary.json
cd /workspace/sync_comm/s3_explore; export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false; W=/workspace
python3 gen_demos.py --tokenizer $W/models/base --out $W/dataB --math --skip-solo > $W/gen_demos_B.log 2>&1 || { echo GEN_FAILED; exit 1; }
HIP_VISIBLE_DEVICES=0 python3 sft_train.py --model $W/models/base --train $W/dataB/demos/social_train.jsonl --val $W/dataB/demos/social_val.jsonl --out $W/sft_B --save 50 > $W/sft_B.log 2>&1
[ -f $W/sft_B/DONE ] || { echo SFT_FAILED; exit 1; }
ln -sfn $W/sft_B/update_50 $W/models/sft_B; echo "SFT_DONE $(date -u +%H:%M)"
[ "$SKIP_CAL" = 1 ] && exit 0      # the difficulty levels are already chosen (tree_env.LEVELS / b2_launch.sh)
python3 - <<'PY'
import json
m = {}
for f in ("add", "mul", "mod"):
    for l in range(5):
        m[f"cal_{f}_{l}"] = {"levels": {"add": l, "mul": l, "mod": l}, "families": [f, f, f]}
json.dump(m, open("/workspace/mathcal.json", "w"))
PY
g=0; for f in add mul mod; do
  items=""; for l in 0 1 2 3 4; do items="$items ${f}_$l:comm:2:all:${CAL_ALLOWANCE:-3000}:cal_${f}_$l"; done
  ( MATH_FILE=/workspace/mathcal.json EVAL_ARGS="--finish-all --seeds 4101 --split dev --trees 32" INFLIGHT=32 bash ops/rl_eval.sh cal $W/models/sft_B $g "$items" > $W/cal_$f.log 2>&1 ) &
  g=$((g+1)); sleep 2
done
wait; echo "CAL_DONE $(date -u +%H:%M)"
