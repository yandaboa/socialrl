#!/bin/bash
# On the pod: once the round's generation has finished: filter -> stop the policy servers -> SFT on one GPU.
# Usage: ROUND=r1 [BASE=/workspace/models/base GPU=4 UPDATES=60 SAVE=20,40,60 PORTS="8200 8201 8202 8203 8204"] ops/sft_round.sh
ROUND=${ROUND:-r1}; R=/workspace/runs/$ROUND; CK=/workspace/ckpt/sft_$ROUND; cd /workspace/sync_comm/s3_math
until grep -q "^done " $R/gen.log; do sleep 20; done
python3 filter_bc.py --tok /workspace/models/base --out $R/sft.jsonl --judge-url http://127.0.0.1:8300/v1 --max-per-problem 4 --val 64 $R/teams*.jsonl > $R/filter.log 2>&1
echo "$(date -u) filtered: $(wc -l < $R/sft.jsonl) train, $(wc -l < $R/sft_val.jsonl) val"
for p in ${PORTS:-8200 8201 8202 8203 8204}; do for pid in $(pgrep -f "[v]llm serve.*--port $p "); do kill $pid; done; done
sleep 25
CUDA_VISIBLE_DEVICES=${GPU:-4} python3 sft_train.py --model ${BASE:-/workspace/models/base} --train $R/sft.jsonl --val $R/sft_val.jsonl --out $CK --updates ${UPDATES:-60} --save ${SAVE:-20,40,60} > $R/sft.log 2>&1
echo "$(date -u) SFT_DONE $(ls $CK)"
