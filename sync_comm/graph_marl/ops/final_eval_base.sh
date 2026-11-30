#!/bin/bash
# On the pod: the pretrained model on the same large held-out sets as ops/final_eval.sh (reference row for every table).
# Output: /workspace/ckpt/pretrained/final_eval_{A,B}/ and math.md. Usage: final_eval_base.sh GPU [N_PER_SPLIT=200]
G=${1:?gpu}; N=${2:-200}; O=/workspace/ckpt/pretrained; P=$((8300 + G)); mkdir -p $O
. /workspace/s3verl/venv/bin/activate; export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
M=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3-1.7B/snapshots/* | head -1)
HIP_VISIBLE_DEVICES=$G vllm serve $M --served-model-name m --host 127.0.0.1 --port $P --dtype bfloat16 --max-model-len 8192 --max-num-seqs 512 \
  --gpu-memory-utilization 0.3 --enable-prefix-caching --generation-config vllm > $O/server.log 2>&1 &
SP=$!
for i in $(seq 120); do curl -s -m 2 localhost:$P/v1/models > /dev/null && break; sleep 3; done
cd /workspace/sync_comm/graph_marl
for E in A B; do
  mkdir -p $O/final_eval_$E; python3 eval_standalone.py $E --model-path $M --url http://127.0.0.1:$P/v1 --n $N --out $O/final_eval_$E 2>/dev/null > $O/final_eval_$E/eval.md
  echo "pretrained, $N mazes per split" > $O/final_eval_$E/DONE
done
python3 math_standalone.py --model-path $M --url http://127.0.0.1:$P/v1 --n 300 2>/dev/null > $O/math.md
kill $SP; sleep 3; echo "FINAL_EVAL_DONE pretrained"
