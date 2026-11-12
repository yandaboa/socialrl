#!/bin/bash
# mi355x-4 pod (native vLLM, 4 GPUs): sample jobs, then judge + score.  JOBS items: cond:set:teams:n:allowance:suffix (cond indep -> gen_sync)
S=/workspace/sync_comm; OUT=$S/out; LOGS=$S/logs; LOG=$LOGS/run_s3.log; mkdir -p $OUT $LOGS
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1
TAG=${TAG:-qwen3p5_4b_pod}; MODEL=${MODEL:-Qwen/Qwen3.5-4B}; PROMPTS=$S/prompts.json
log() { echo "$(date -u +%FT%TZ) $*" >> $LOG; }
killsrv() { pkill -f "vllm serve"; sleep 3; pkill -9 -f "EngineCore"; sleep 2; }
killsrv
pids=(); urls=()
for g in 0 1 2 3; do
  HIP_VISIBLE_DEVICES=$g nohup vllm serve $MODEL --served-model-name $TAG --host 127.0.0.1 --port $((8200+g)) --dtype bfloat16 --gpu-memory-utilization 0.85 \
    --max-model-len 16384 --max-num-seqs ${MAXSEQS:-192} --max-num-batched-tokens ${MAXBATCH:-4096} --enable-auto-tool-choice --tool-call-parser qwen3_coder --enable-prefix-caching --seed 0 > $LOGS/serve_${TAG}_$g.log 2>&1 &
  pids+=($!); urls+=("http://127.0.0.1:$((8200+g))/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
ok=0; for i in $(seq 120); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8200+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
[ $ok != 1 ] && { log "servers FAILED"; exit 1; }
log "servers up"
cd $S
for job in ${JOBS:-"s3_coord:math_500:2:8:4096:" "s3_coord_min:math_500:2:8:4096:" "s3:math_500:2:8:4096:" "s3_nocomm:math_500:2:8:4096:" "indep:math_500:2:8:4096:"}; do
  IFS=: read cond es T n allow suf <<< "$job"
  f=$OUT/${TAG}__${es}__${cond}${suf}.pkl; [ -f $f ] && continue
  if [ $cond = indep ]; then
    python3 $S/gen_sync.py --model $TAG --model-path $MODEL --tokenizer Qwen/Qwen3-4B-Base --urls $URLS --prompts $PROMPTS --set $es --cond indep --teams $T --thinking 0 --solve-tokens $allow --concurrency 512 --out $f > $LOGS/gen_${TAG}__${es}__${cond}${suf}.log 2>&1
  else
    python3 $S/gen_s3.py --model $TAG --model-path $MODEL --tokenizer Qwen/Qwen3-4B-Base --urls $URLS --prompts $PROMPTS --set $es --cond $cond --teams $T --n $n --allowance $allow --out $f.gen > $LOGS/gen_${TAG}__${es}__${cond}${suf}.log 2>&1
    [ -f $f.gen ] && python3 - <<PYX
import pickle; d = pickle.load(open("$f.gen", "rb"))
for r in d: r["cond"] = "$cond$suf"
pickle.dump(d, open("$f", "wb"))
PYX
    rm -f $f.gen
  fi
  log "$es $cond$suf $( [ -f $f ] && echo ok || echo FAILED) $(grep -h 'teams in\|solve done' $LOGS/gen_${TAG}__${es}__${cond}${suf}.log | tail -1)"
done
log "sampling done; stopping servers"; kill ${pids[@]} 2>/dev/null; sleep 5; killsrv
jp=(); for g in 0 1 2 3; do HIP_VISIBLE_DEVICES=$g nohup vllm serve Qwen/Qwen3-4B-Instruct-2507 --served-model-name judge --host 127.0.0.1 --port $((8100+g)) --dtype bfloat16 --gpu-memory-utilization 0.85 --max-model-len 65536 --max-num-seqs 128 --max-num-batched-tokens 32768 --enable-prefix-caching > $LOGS/judge_$g.log 2>&1 & jp+=($!); done
for i in $(seq 120); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1 JUDGE_MODEL=judge JUDGE_MAX_CONCURRENCY=128 JUDGE_MAX_TOKENS=4096
for f in $OUT/${TAG}__*.pkl; do [ -f ${f%.pkl}.clusters.json ] && continue; python3 $S/judge_pod.py $f ${f%.pkl}.clusters.json > $LOGS/judge_$(basename $f .pkl).log 2>&1; log "judged $f $(tail -1 $LOGS/judge_$(basename $f .pkl).log)"; done
kill ${jp[@]} 2>/dev/null; sleep 3; killsrv
python3 $S/score_board.py $OUT >> $LOG 2>&1
log "ALL DONE"
