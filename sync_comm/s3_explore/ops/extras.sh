#!/bin/bash
# On the pod, alongside pipeline.sh. Evaluation is slower than planned: decoding is bound by reading the key-value cache of long
# histories (about 1 hour per depth-3 condition on one GPU), so the conditions the spec lists run first in pipeline.sh, and
# these additions follow on GPU 0 once the solo-SFT evaluations are done (GPU 1 stays on the team-SFT conditions):
#   1. the spec's proposed tie-break (first listed door instead of a random one): fine-tune on team demonstrations regenerated
#      with it and evaluate at depth 2 with messaging on and removed;
#   2. the team-SFT checkpoints at updates 10 and 25 on the depth-2 development trees (the development split, so held-out
#      evaluation outcomes never inform a checkpoint choice);
#   3. if GPU 1 is still busy, the first-door tie-break policy at depth 3 with three of the six seeds.
# Not run: the base model with messaging removed (not in the spec's list; pipeline.sh skips it through placeholder summaries).
# Usage: setsid nohup extras.sh > /workspace/s3x/extras.log 2>&1 &
H=$(dirname "$(readlink -f "$0")"); W=/workspace/s3x; cd /workspace/s3_explore
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
[ -f $W/data_first/demos/summary.json ] || python3 gen_demos.py --tokenizer $W/base --out $W/data_first --tie-break first > $W/gen_demos_first.log 2>&1
(
  until [ -f $W/eval/solo_sft_nocomm_d3/summary.json ]; do sleep 20; done; sleep 25
  [ -f $W/runs/social_first/DONE ] || HIP_VISIBLE_DEVICES=0 python3 sft_train.py --model $W/base --train $W/data_first/demos/social_train.jsonl --val $W/data_first/demos/social_val.jsonl --out $W/runs/social_first > $W/sft_social_first.log 2>&1
  [ -f $W/runs/social_first/DONE ] && INFLIGHT=40 bash $H/eval_queue.sh social_first_sft $W/runs/social_first/update_50 0 "comm:2 nocomm:2"
  for u in 10 25; do INFLIGHT=40 EVAL_ARGS="--split dev" bash $H/eval_queue.sh social_u${u}_dev $W/runs/social/update_$u 0 "comm:2"; done
  # while GPU 1 is still on the delivery-drop control: the first-door tie-break policy at depth 3, three seeds only
  [ -f $W/runs/social_first/DONE ] && [ ! -f $W/eval/social_sft_drop_d3/summary.json ] && EVAL_ARGS="--seeds 4101,4102,4103" bash $H/eval_queue.sh social_first_sft $W/runs/social_first/update_50 0 "comm:3"
) &
wait
until [ -f $W/eval/social_sft_drop_d3/summary.json ]; do sleep 20; done
until [ -f $W/ALL_DONE ]; do sleep 20; done
for d in 2 3; do grep -q placeholder $W/eval/base_nocomm_d$d/summary.json 2>/dev/null && rm -r $W/eval/base_nocomm_d$d; done
date -u > $W/EXTRAS_DONE; echo EXTRAS_DONE
