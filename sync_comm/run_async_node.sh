#!/bin/bash
# MI355X node: Qwen3.5-4B (vLLM 0.19.1 image under proot) through indep/sync/insight/leader (gen_sync) and async/async_claim (gen_async); then judge + score.
S=/root/work/sync_comm; OUT=$S/out; LOGS=$S/logs; LOG=$LOGS/run_async.log; mkdir -p $OUT $LOGS $OUT/tests
V=${V:-019}; TAG=${TAG:-qwen3p5_4b_v$V}; MODEL=Qwen/Qwen3.5-4B; PROMPTS=/root/work/passk_eval/prompts.json
log() { echo "$(date -u +%FT%TZ) $*" >> $LOG; }
mv $OUT/_test_*.pkl $OUT/tests/ 2>/dev/null
bash $S/kill_servers.sh
pids=(); urls=()
for g in 0 1 2 3; do
  MODEL=$MODEL NAME=$TAG GPU=$g PORT=$((8200+g)) MAXSEQS=128 EXTRA="--max-num-batched-tokens 2048" PREFIX=--enable-prefix-caching nohup /root/work/rootfs/serve$V.sh > $LOGS/serve${V}_${g}.log 2>&1 &
  pids+=($!); urls+=("http://127.0.0.1:$((8200+g))/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
ok=0; for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8200+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
[ $ok != 1 ] && { log "servers FAILED"; exit 1; }
log "servers up"
source /root/work/env.sh; cd $S; PY="/root/work/rootfs/run$V.sh python"
run_sync() { es=$1; cond=$2; T=$3; tokens=$4; f=$OUT/${TAG}__${es}__${cond}.pkl; [ -f $f ] && return
  $PY $S/gen_sync.py --model $TAG --model-path $MODEL --tokenizer Qwen/Qwen3-4B-Base --urls $URLS --prompts $PROMPTS --set $es --cond $cond --teams $T --thinking 0 --solve-tokens $tokens --concurrency 512 --out $f > $LOGS/gen_${TAG}__${es}__${cond}.log 2>&1
  log "$es $cond $( [ -f $f ] && echo ok || echo FAILED)"; }
run_async() { es=$1; cond=$2; T=$3; tokens=$4; f=$OUT/${TAG}__${es}__${cond}.pkl; [ -f $f ] && return
  $PY $S/gen_async.py --model $TAG --model-path $MODEL --tokenizer Qwen/Qwen3-4B-Base --urls $URLS --prompts $PROMPTS --set $es --cond $cond --teams $T --solve-tokens $tokens --inject inline --boundary stop --teams-inflight 16 --out $f > $LOGS/gen_${TAG}__${es}__${cond}.log 2>&1
  log "$es $cond $( [ -f $f ] && echo ok || echo FAILED) $(tail -2 $LOGS/gen_${TAG}__${es}__${cond}.log | head -1)"; }
for job in ${JOBS:-"async:math_500:2:4096" "async_claim:math_500:2:4096" "indep:math_500:4:4096" "sync:math_500:4:4096" "insight:math_500:2:4096" "leader:math_500:2:4096" "async:aime25:8:8192" "async_claim:aime25:8:8192" "indep:aime25:8:8192" "sync:aime25:8:8192" "insight:aime25:8:8192"}; do
  IFS=: read cond es T tokens <<< "$job"
  case $cond in async*) run_async $es $cond $T $tokens;; *) run_sync $es $cond $T $tokens;; esac
done
log "sampling done; stopping servers"
kill ${pids[@]} 2>/dev/null; sleep 5; bash $S/kill_servers.sh; sleep 5
cd /root/work
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.85 JUDGE_AITER=1 JUDGE_MAX_BATCHED=32768 nohup ./run_judge4b_cg.sh > $LOGS/judge_$g.log 2>&1 & done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MODEL=judge JUDGE_DISABLE_THINKING=1 JUDGE_MAX_CONCURRENCY=256 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=2048 PYTHONPATH=/root/work/polyepo_fast:$PYTHONPATH
cd /root/work/run
for f in $OUT/${TAG}__*.pkl; do [ -f ${f%.pkl}.clusters.json ] && continue; python $S/judge_teams.py $f ${f%.pkl}.clusters.json > $LOGS/judge_$(basename $f .pkl).log 2>&1; log "judged $f"; done
pkill -f "[v]llm serve"; sleep 5
HIP_VISIBLE_DEVICES= python $S/score_board.py $OUT >> $LOG 2>&1
log "ALL DONE"
