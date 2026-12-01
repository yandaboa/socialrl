#!/bin/bash
# On the pod: serve one model on one GPU and run a list of evaluations against it, then stop the server.
# Usage: eval_queue.sh LABEL MODEL_DIR GPU "cond:depth cond:depth ..."   (cond = comm | nocomm | drop)
LAB=${1:?label}; M=${2:?model}; G=${3:?gpu}; H=$(dirname "$(readlink -f "$0")"); E=/workspace/s3x/eval
bash $H/serve.sh $M $G || exit 1
cd /workspace/s3_explore; export TOKENIZERS_PARALLELISM=false
for cd in $4; do
  c=${cd%%:*}; d=${cd##*:}; O=$E/${LAB}_${c}_d$d
  [ -f $O/summary.json ] && { echo "skip $O"; continue; }
  mkdir -p $O
  python3 eval_explore.py --tokenizer $M --url http://127.0.0.1:$((8300 + G))/v1 --cond $c --depth $d --out $O --label "$LAB $c" --episodes-in-flight ${INFLIGHT:-24} ${EVAL_ARGS} > $O/eval.log 2>&1 \
    && echo "EVAL_DONE $O $(date -u +%H:%M)" || echo "EVAL_FAILED $O"
done
kill $(cat /workspace/s3x/serve_gpu$G.pid) 2>/dev/null; sleep 8
