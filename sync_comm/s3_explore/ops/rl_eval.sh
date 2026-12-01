#!/bin/bash
# On the pod: serve MODEL on one GPU with vLLM and run a list of held-out evaluations against it, then stop the server.
# Usage: rl_eval.sh LABEL MODEL_DIR GPU "name:cond:depth:exits:allowance[:mathkey[:all]] ..."      (cond = comm | nocomm | drop; exits = 1 | all | k)
#   mathkey (setting B) names an entry of MATH_FILE (default /workspace/mathB.json) that is passed as Tree(math=...); a 7th field makes
#   every explorer run to its own end (per-explorer completion rates) instead of stopping the episode at the first exit.
#   optional: EVAL_ARGS extra arguments for every evaluation, INFLIGHT episodes in flight (24)
# Output: /workspace/evals/LABEL/NAME/{summary.json,metrics.jsonl,episodes.jsonl,eval.log}
LAB=${1:?label}; M=${2:?model}; G=${3:?gpu}; P=$((8300 + G)); E=/workspace/evals/$LAB; mkdir -p $E
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
HIP_VISIBLE_DEVICES=$G setsid nohup vllm serve $M --served-model-name m --host 127.0.0.1 --port $P --dtype bfloat16 --max-model-len 32768 --max-num-seqs 256 \
  --gpu-memory-utilization ${UTIL:-0.9} --enable-prefix-caching --generation-config vllm > $E/serve.log 2>&1 < /dev/null &
SP=$!
up=0; for i in $(seq 200); do curl -s -m 2 localhost:$P/v1/models > /dev/null && { up=1; break; }; kill -0 $SP 2>/dev/null || break; sleep 3; done
[ $up = 1 ] || { echo "SERVE_FAILED $LAB (see $E/serve.log; the GPU must be idle)"; kill $SP 2>/dev/null; exit 1; }
cd /workspace/sync_comm/s3_explore
for item in $4; do
  IFS=: read name cond depth exits alw mk fa <<< "$item"; O=$E/$name
  MJ=""; [ -n "$mk" ] && MJ=$(python3 -c "import json;print(json.dumps(json.load(open('${MATH_FILE:-/workspace/mathB.json}'))['$mk']))")
  [ -f $O/summary.json ] && { echo "skip $O"; continue; }
  mkdir -p $O
  python3 eval_explore.py --tokenizer $M --url http://127.0.0.1:$P/v1 --cond $cond --depth $depth --exits $exits --allowance $alw --out $O --label "$LAB $name" \
    --episodes-in-flight ${INFLIGHT:-24} ${MJ:+--math "$MJ"} ${fa:+--finish-all} ${EVAL_ARGS} > $O/eval.log 2>&1 && echo "EVAL_DONE $LAB/$name $(date -u +%H:%M)" || echo "EVAL_FAILED $LAB/$name"
done
kill $SP 2>/dev/null; sleep 8
