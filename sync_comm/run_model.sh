#!/bin/bash
# Run the full sync-comm job list for one model on 4 GPUs: start 4 servers, run every (set, cond) job against all 4, stop.
# usage: run_model.sh TAG MODEL_PATH [PARSER] [THINKING]   (env: PLATFORM, GPUS="0 1 2 3", BASEPORT=8200, SETS, CONDS, OUT, PROMPTS, EXTRA, PY)
set -u
TAG=$1; MODEL=$2; PARSER=${3:-hermes}; THINK=${4:-}
S=$(dirname $(readlink -f $0)); OUT=${OUT:-/root/work/sync_comm/out}; LOGS=${LOGS:-/root/work/sync_comm/logs}; mkdir -p $OUT $LOGS
PROMPTS=${PROMPTS:-/root/work/passk_eval/prompts.json}; BASEPORT=${BASEPORT:-8200}; GPUS=${GPUS:-"0 1 2 3"}; PY=${PY:-python3}
SETS=${SETS:-"aime25:8 math_500:4"}; CONDS=${CONDS:-"sync private indep"}
log() { echo "$(date -u +%FT%TZ) $TAG $*" >> $LOGS/run.log; }
pids=(); urls=()
for g in $GPUS; do
  p=$((BASEPORT+g))
  MODEL=$MODEL NAME=$TAG GPU=$g PORT=$p PARSER=$PARSER PLATFORM=${PLATFORM:-cuda} EXTRA="${EXTRA:-}" bash $S/serve.sh > $LOGS/serve_${TAG}_$g.log 2>&1 &
  pids+=($!); urls+=("http://127.0.0.1:$p/v1")
done
URLS=$(IFS=,; echo "${urls[*]}")
ok=0; for i in $(seq 120); do sleep 10; ok=1; for g in $GPUS; do curl -s -m 5 localhost:$((BASEPORT+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
if [ $ok != 1 ]; then log "servers FAILED to start"; kill ${pids[@]} 2>/dev/null; exit 1; fi
log "servers up"
for st in $SETS; do es=${st%%:*}; T=${st##*:}
  for cond in $CONDS; do
    f=$OUT/${TAG}__${es}__${cond}.pkl; [ -f $f ] && continue
    th=(); [ -n "$THINK" ] && th=(--thinking $THINK)
    $PY $S/gen_sync.py --model $TAG --model-path $MODEL --urls $URLS --prompts $PROMPTS --set $es --cond $cond --teams $T --out $f --tokenizer ${PROMPT_TOKENIZER:-Qwen/Qwen3-4B-Base} "${th[@]}" ${GEN_EXTRA:-} > $LOGS/gen_${TAG}__${es}__${cond}.log 2>&1
    log "$es $cond $( [ -f $f ] && echo ok || echo FAILED) $(grep -h "round 1 done" $LOGS/gen_${TAG}__${es}__${cond}.log | tail -1)"
  done
done
kill ${pids[@]} 2>/dev/null; sleep 3; pkill -f "[v]llm serve.*--served-model-name $TAG" 2>/dev/null
log "done"
