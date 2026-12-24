#!/bin/bash
# Workstation check of the whole loop without vLLM: fake_vllm.py as the policy server, trainer.py on two GPUs with the small
# model, loop.py with oversampling, evaluation, checkpoints and both schedules. Usage: test_loop.sh [sync|lag1] [MODEL_DIR]
SCHED=${1:-sync}; P=${PY:-$HOME/.venvs/s3explore/bin/python}; M=${2:-$(ls -d ~/.cache/huggingface/hub/models--Qwen--Qwen3.5-0.8B/snapshots/*/)}
D=${TMP:-/tmp}/tpu_loop_test_$SCHED; rm -rf $D; mkdir -p $D/io; cd "$(dirname "$(readlink -f "$0")")"
$P - <<PY
import pandas as pd
rows = [{"data_source": "polaris", "prompt": [{"role": "user", "content": f"What is {i} + {42 - i}?"}], "agent_name": "s3_team", "ability": "math",
         "reward_model": {"style": "rule", "ground_truth": "42"}, "extra_info": {"problem": f"What is {i} + {42 - i}?", "answer": "42"}} for i in range(40)]
pd.DataFrame(rows).to_parquet("$D/train.parquet"); pd.DataFrame([{**r, "data_source": "math_500"} for r in rows[:3]]).to_parquet("$D/val.parquet")
PY
$P fake_vllm.py --tok $M --port 8399 > $D/fake.log 2>&1 & FAKE=$!
PLAT=cuda $P -m torch.distributed.run --nproc_per_node=${NPROC:-2} trainer.py --model $M --io $D/io --weights $D/weights --ckpt $D/ckpt --micro-tokens 4096 --len-step 512 --shard ${SHARD:-fsdp2} > $D/trainer.log 2>&1 & TR=$!
timeout 900 $P loop.py --run $D --tok $M --policy-urls http://127.0.0.1:8399/v1 --weights $D/weights --data $D/train.parquet --val $D/val.parquet --arm any_len --schedule $SCHED \
  --steps 4 --prompts 2 --mini 1 --oversample 4 --teams-per 4 --team-n 2 --allowance 256 --resp-cap 512 --save-every 2 --resume-every 1 --val-every 2 --val-count 3 2>&1 | grep -v -i "warn" | tail -20
sleep 3; kill $FAKE 2>/dev/null; wait $TR 2>/dev/null
echo "--- trainer"; grep "^\[trainer 0" $D/trainer.log | tail -6; echo "--- files"; ls $D $D/teams $D/ckpt | tr '\n' ' '; echo; wc -l $D/steps.jsonl $D/teams/*.jsonl | head -5; tail -1 $D/teams/oversample.jsonl | cut -c1-400
