#!/bin/bash
# Merged protocol eval on one pod (4 GPUs): opening round + free-form messaging with small chunks, three prompt variants,
# against no communication and free-form only.  MATH-500, teams of 4.  usage: run_open_eval.sh TAG HF_MODEL [LIMIT]
S=/workspace/sync_comm; OUT=$S/out; LOGS=$S/logs; LOG=$LOGS/run_open.log; mkdir -p $OUT $LOGS
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1
TAG=$1; MODEL=$2; LIMIT=${3:-0}; PROMPTS=$S/prompts.json; PIECE=${PIECE:-128}; TEAMS=${TEAMS:-2}; ALLOW=${ALLOW:-6144}
CONDS=${CONDS:-"s3_nocomm s3_goal s3o_goal s3o_talk s3o_pair"}
log() { echo "$(date -u +%FT%TZ) $*" >> $LOG; }
killsrv() { for p in $(pgrep -f "vllm serve"); do kill $p 2>/dev/null; done; sleep 3; for p in $(pgrep -f "EngineCore"); do kill -9 $p 2>/dev/null; done; sleep 2; }
killsrv; pids=(); urls=()
for g in 0 1 2 3; do
  HIP_VISIBLE_DEVICES=$g nohup vllm serve $MODEL --served-model-name $TAG --host 127.0.0.1 --port $((8200+g)) --dtype bfloat16 --gpu-memory-utilization 0.85 \
    --max-model-len 16384 --max-num-seqs 192 --max-num-batched-tokens 4096 --enable-auto-tool-choice --tool-call-parser qwen3_coder --enable-prefix-caching --seed 0 > $LOGS/serve_${TAG}_$g.log 2>&1 &
  pids+=($!); urls+=("http://127.0.0.1:$((8200+g))/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
ok=0; for i in $(seq 120); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8200+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
[ $ok != 1 ] && { log "$TAG servers FAILED"; exit 1; }
log "$TAG servers up"; cd $S
for cond in $CONDS; do
  f=$OUT/${TAG}__math_500__${cond}_p${PIECE}.pkl; [ -f $f ] && continue
  timeout 3000 python3 $S/gen_s3.py --model $TAG --model-path $MODEL --tokenizer Qwen/Qwen3-4B-Base --urls $URLS --prompts $PROMPTS --set math_500 --cond $cond --teams $TEAMS --n 4 \
    --allowance $ALLOW --piece $PIECE --limit $LIMIT --out $f > $LOGS/gen_${TAG}__${cond}_p${PIECE}.log 2>&1
  log "$TAG $cond $( [ -f $f ] && echo ok || echo FAILED) $(grep -h 'teams in' $LOGS/gen_${TAG}__${cond}_p${PIECE}.log | tail -1 | cut -c1-150)"
done
log "$TAG sampling done"; kill ${pids[@]} 2>/dev/null; sleep 5; killsrv
jp=(); for g in 0 1 2 3; do HIP_VISIBLE_DEVICES=$g nohup vllm serve Qwen/Qwen3-4B-Instruct-2507 --served-model-name judge --host 127.0.0.1 --port $((8100+g)) --dtype bfloat16 --gpu-memory-utilization 0.85 --max-model-len 65536 --max-num-seqs 128 --max-num-batched-tokens 16384 --enable-prefix-caching > $LOGS/judge_srv_$g.log 2>&1 & jp+=($!); done
for i in $(seq 120); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1 JUDGE_MODEL=judge JUDGE_MAX_CONCURRENCY=128 JUDGE_MAX_TOKENS=4096
for f in $OUT/${TAG}__*.pkl; do [ -f ${f%.pkl}.clusters.json ] && continue; python3 $S/judge_pod.py $f ${f%.pkl}.clusters.json > $LOGS/judge_$(basename $f .pkl).log 2>&1; log "judged $(basename $f) $(tail -1 $LOGS/judge_$(basename $f .pkl).log | cut -c1-120)"; done
kill ${jp[@]} 2>/dev/null; sleep 3; killsrv
python3 $S/score_board.py $OUT >> $LOG 2>&1
python3 $S/open_eval_table.py $TAG >> $LOG 2>&1
log "$TAG ALL DONE"
