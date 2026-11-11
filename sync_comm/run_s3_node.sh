#!/bin/bash
# MI355X node (4 free GPUs): Qwen3.5-4B under the s3 harness; judge + score afterwards.
S=/root/work/sync_comm; OUT=$S/out; LOGS=$S/logs; LOG=$LOGS/run_s3.log; mkdir -p $OUT $LOGS
TAG=${TAG:-qwen3p5_4b_v029}; MODEL=Qwen/Qwen3.5-4B; PROMPTS=/root/work/passk_eval/prompts.json; PY="/root/work/rootfs/run029.sh python"
log() { echo "$(date -u +%FT%TZ) $*" >> $LOG; }
bash $S/kill_servers.sh
pids=(); urls=()
for g in 0 1 2 3; do
  MODEL=$MODEL NAME=$TAG GPU=$g PORT=$((8200+g)) MAXSEQS=128 nohup /root/work/rootfs/serve029.sh > $LOGS/serve029_${g}.log 2>&1 &
  pids+=($!); urls+=("http://127.0.0.1:$((8200+g))/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
ok=0; for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8200+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
[ $ok != 1 ] && { log "servers FAILED"; exit 1; }
log "servers up"
cd $S
# job spec: cond:set:teams:n:allowance:tag_suffix
for job in ${JOBS:-"s3:math_500:2:8:4096:" "s3_nocomm:math_500:2:8:4096:" "s3:aime25:8:8:8192:" "s3:math_500:2:4:4096:_n4" "s3:math_500:1:16:4096:_n16"}; do
  IFS=: read cond es T n allow suf <<< "$job"
  f=$OUT/${TAG}__${es}__${cond}${suf}.pkl; [ -f $f ] && continue
  $PY $S/gen_s3.py --model $TAG --model-path $MODEL --tokenizer Qwen/Qwen3-4B-Base --urls $URLS --prompts $PROMPTS --set $es --cond $cond --teams $T --n $n --allowance $allow --out $f.gen 2>&1 > $LOGS/gen_${TAG}__${es}__${cond}${suf}.log
  # the pkl's cond field must carry the suffix so the report keys differ
  [ -f $f.gen ] && $PY - <<PYX
import pickle; d = pickle.load(open("$f.gen", "rb"))
for r in d: r["cond"] = "$cond$suf"
pickle.dump(d, open("$f", "wb"))
PYX
  rm -f $f.gen
  log "$es $cond$suf $( [ -f $f ] && echo ok || echo FAILED) $(grep -h 'teams in' $LOGS/gen_${TAG}__${es}__${cond}${suf}.log | tail -1)"
done
log "sampling done; stopping servers"
kill ${pids[@]} 2>/dev/null; sleep 5; bash $S/kill_servers.sh; sleep 5
source /root/work/env.sh; cd /root/work
export JUDGE_EXTRA="--max-model-len 65536"
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.85 JUDGE_AITER=1 JUDGE_MAX_BATCHED=32768 nohup ./run_judge4b_cg.sh > $LOGS/judge_$g.log 2>&1 & done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MODEL=judge JUDGE_DISABLE_THINKING=1 JUDGE_MAX_CONCURRENCY=256 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=4096 JUDGE_EXTRA="--max-model-len 65536" PYTHONPATH=/root/work/polyepo_fast:$PYTHONPATH
cd /root/work/run
for f in $OUT/${TAG}__*.pkl; do [ -f ${f%.pkl}.clusters.json ] && continue; python $S/judge_teams.py $f ${f%.pkl}.clusters.json > $LOGS/judge_$(basename $f .pkl).log 2>&1; log "judged $f"; done
pkill -f "[v]llm serve"; sleep 5
HIP_VISIBLE_DEVICES= python $S/score_board.py $OUT >> $LOG 2>&1
log "ALL DONE"
