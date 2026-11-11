#!/bin/bash
# Orchestrates the zero-training board test on the node once the pass@k sweep has released the GPUs.
# Phase 1: sample private/board conditions (4 GPUs, job queue). Phase 2: start 4 judges, cluster all teams. Phase 3: score.
source /root/work/env.sh
cd /root/work/run
B=/root/work/board_eval; OUT=$B/out; mkdir -p $OUT $B/logs
until ! pgrep -f "[g]en_eval.py" >/dev/null; do sleep 60; done
echo "$(date) sweep sampling finished; starting board sampling" >> $B/run.log
J=$B/jobs.txt
> $J
for model in polyepo_500 base; do for es in math_500 aime25; do for cond in board private; do echo "$model $es $cond" >> $J; done; done; done
worker() {
  GPU=$1
  while true; do
    job=$(flock $J.lock bash -c "line=\$(head -1 $J); [ -n \"\$line\" ] && sed -i 1d $J; echo \"\$line\"")
    [ -z "$job" ] && break
    set -- $job; name=$1; es=$2; cond=$3; f=$OUT/${name}__${es}__${cond}.pkl
    path=/root/work/passk_eval/models/$name; [ $name = base ] && path=Qwen/Qwen3-4B-Base
    [ -f $f ] && continue
    HIP_VISIBLE_DEVICES=$GPU VLLM_ROCM_USE_AITER=0 timeout 14400 python $B/gen_board.py $path /root/work/passk_eval/prompts.json $es $cond 8 $f > $B/logs/${name}__${es}__${cond}.log 2>&1
    echo "$(date) gpu$GPU done $name $es $cond $( [ -f $f ] && echo ok || echo FAILED)" >> $B/run.log
  done
}
for g in 0 1 2 3; do worker $g & done; wait
echo "$(date) sampling done; starting judges" >> $B/run.log
cd /root/work
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.85 JUDGE_AITER=1 JUDGE_MAX_BATCHED=32768 nohup ./run_judge4b_cg.sh > $B/logs/judge_$g.log 2>&1 & done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MODEL=judge JUDGE_DISABLE_THINKING=1 JUDGE_MAX_CONCURRENCY=256 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=2048
export PYTHONPATH=/root/work/polyepo_fast:$PYTHONPATH
cd /root/work/run
for f in $OUT/*.pkl; do python $B/judge_teams.py $f ${f%.pkl}.clusters.json > $B/logs/judge_$(basename $f .pkl).log 2>&1; done
for model in polyepo_500 base; do for es in math_500 aime25; do
  src=/root/work/passk_eval/out/${model}__${es}.pkl; dst=$OUT/${model}__${es}__indep
  python $B/judge_teams.py $src $dst.clusters.json 64 > $B/logs/judge_${model}__${es}__indep.log 2>&1
  python - <<PY
import pickle; d=pickle.load(open("$src","rb"))
for r in d: r["texts"]=r["texts"][:64]; r["lens"]=r["lens"][:64]; r["cond"]="indep"
pickle.dump(d, open("$dst.pkl","wb"))
PY
done; done
pkill -f "[v]llm serve" ; sleep 5
echo "$(date) judging done; scoring" >> $B/run.log
HIP_VISIBLE_DEVICES= python $B/score_board.py $OUT >> $B/run.log 2>&1
echo "$(date) ALL DONE" >> $B/run.log
