#!/bin/bash
# $1=gpu $2=port $3=tag $4=concurrencies (space sep) ; rest = extra vllm serve args
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1
G=$1; P=$2; TAG=$3; CONC=$4; shift 4; L=/workspace/s3verl/bench; mkdir -p $L
HIP_VISIBLE_DEVICES=$G nohup vllm serve Qwen/Qwen3.5-4B --served-model-name policy --host 127.0.0.1 --port $P --dtype bfloat16 \
  --gpu-memory-utilization 0.45 --max-model-len 16384 --max-num-seqs 256 --max-num-batched-tokens 8192 --enable-prefix-caching --seed 0 "$@" > $L/serve_$TAG.log 2>&1 &
for i in $(seq 160); do sleep 5; curl -s -m 3 localhost:$P/v1/models >/dev/null && break; done
curl -s -m 3 localhost:$P/v1/models >/dev/null || { echo "$TAG server failed"; grep -E "Error|error" $L/serve_$TAG.log | tail -5; exit 1; }
for c in $CONC; do
  vllm bench serve --backend vllm --base-url http://127.0.0.1:$P --model policy --tokenizer Qwen/Qwen3.5-4B --dataset-name ${DS:-random} ${DSARGS:---random-input-len 1024 --random-output-len 2048} \
    --num-prompts $((c*2)) --max-concurrency $c --ignore-eos --seed 0 --temperature 1.0 > $L/bench_${TAG}_c$c.txt 2>&1
  echo "$TAG c=$c: $(grep -E "Output token throughput" $L/bench_${TAG}_c$c.txt | awk '{print $NF}') tok/s, TPOT $(grep "Mean TPOT" $L/bench_${TAG}_c$c.txt | awk '{print $NF}') ms, accept $(grep -iE "acceptance rate|Acceptance length" $L/bench_${TAG}_c$c.txt | awk '{print $NF}' | paste -sd/)"
done
pkill -f "port $P"; sleep 3
