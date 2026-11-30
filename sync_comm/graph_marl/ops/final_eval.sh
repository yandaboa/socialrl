#!/bin/bash
# On the pod, after a run has been stopped: export its latest checkpoint to a HF model, serve it on one GPU, and evaluate it on a
# larger held-out set than the in-training evals (same eval mazes plus more seeds), then stop the server.
# Experiment B runs also get the standalone arithmetic check. Output: /workspace/ckpt/RUN/final_eval/{eval.md,teams.jsonl,samples,math.md}
# Usage: final_eval.sh RUN GPU [N_PER_SPLIT=200]
R=${1:?run}; G=${2:?gpu}; N=${3:-200}; O=/workspace/ckpt/$R; P=$((8300 + G)); H=$(dirname "$(readlink -f "$0")")
. /workspace/s3verl/venv/bin/activate; export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
S=$(cat $O/ckpt/latest_checkpointed_iteration.txt); M=$O/hf/step$S
[ -f $M/model.safetensors ] || bash $H/export_hf.sh $R $S
EXP=$(python3 -c "import json;print(json.load(open('$O/data/meta.json'))['exp'])")
mkdir -p $O/final_eval
HIP_VISIBLE_DEVICES=$G vllm serve $M --served-model-name m --host 127.0.0.1 --port $P --dtype bfloat16 --max-model-len 8192 --max-num-seqs 512 \
  --gpu-memory-utilization ${UTIL:-0.3} --enable-prefix-caching --generation-config vllm > $O/final_eval/server.log 2>&1 &
SP=$!
up=0; for i in $(seq 120); do curl -s -m 2 localhost:$P/v1/models > /dev/null && { up=1; break; }; kill -0 $SP 2>/dev/null || break; sleep 3; done
[ $up = 1 ] || { echo "FINAL_EVAL_FAILED $R: server did not start (see $O/final_eval/server.log; the GPU must be idle)"; kill $SP 2>/dev/null; exit 1; }
cd /workspace/sync_comm/graph_marl
python3 eval_standalone.py $EXP --model-path $M --url http://127.0.0.1:$P/v1 --n $N --out $O/final_eval 2>/dev/null > $O/final_eval/eval.md
[ $EXP = B ] && python3 math_standalone.py --model-path $M --url http://127.0.0.1:$P/v1 --n 300 2>/dev/null > $O/final_eval/math.md
kill $SP; sleep 3; echo "step $S, $N mazes per split" > $O/final_eval/DONE; echo "FINAL_EVAL_DONE $R step $S"
