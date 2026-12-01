#!/bin/bash
# On the pod (2 GPUs): the whole SFT replication. Social SFT on GPU 0 and solo SFT on GPU 1 in parallel; then the evaluations:
#   GPU 0: base model (with and without messaging), then the solo SFT policy as independent best-of-4
#   GPU 1: social SFT policy with messaging, with messaging removed, and with deliveries dropped
# each at depth 2 (held-out shallow trees, the SFT depth) and depth 3 (deeper transfer), 32 held-out trees x 6 evaluation seeds.
# Usage: setsid nohup pipeline.sh > /workspace/s3x/pipeline.log 2>&1 &
H=$(dirname "$(readlink -f "$0")"); W=/workspace/s3x; D=$W/data/demos; cd /workspace/s3_explore
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
for k in social:0 solo:1; do
  n=${k%%:*}; g=${k##*:}
  [ -f $W/runs/$n/DONE ] || HIP_VISIBLE_DEVICES=$g python3 sft_train.py --model $W/base --train $D/${n}_train.jsonl --val $D/${n}_val.jsonl --out $W/runs/$n > $W/sft_$n.log 2>&1 &
done
wait
for n in social solo; do [ -f $W/runs/$n/DONE ] && echo "SFT_DONE $n $(date -u +%H:%M)" || { echo "SFT_FAILED $n"; tail -5 $W/sft_$n.log; }; done
[ -f $W/runs/social/DONE ] && [ -f $W/runs/solo/DONE ] || exit 1
( bash $H/eval_queue.sh base $W/base 0 "comm:2 comm:3 nocomm:2 nocomm:3"; bash $H/eval_queue.sh solo_sft $W/runs/solo/update_50 0 "nocomm:2 nocomm:3" ) &
( bash $H/eval_queue.sh social_sft $W/runs/social/update_50 1 "comm:2 comm:3 nocomm:2 nocomm:3 drop:2 drop:3" ) &
wait
date -u > $W/ALL_DONE; echo ALL_DONE
