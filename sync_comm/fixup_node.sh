#!/bin/bash
# After run_node finishes: rerun the AIME25 critique jobs with a 16k context, re-judge and re-score them.
source /root/work/env.sh
S=/root/work/sync_comm; LOG=$S/logs/run.log; export OUT=$S/out LOGS=$S/logs PLATFORM=rocm PY=python PROMPT_TOKENIZER=Qwen/Qwen3-4B-Base MAXLEN=16384 CONDS=critique SETS="aime25:8"
until grep -q "ALL DONE" $LOG; do sleep 60; done
for t in qwen3_4b_base polyepo_500; do rm -f $OUT/${t}__aime25__critique.pkl $OUT/${t}__aime25__critique.scores.json $OUT/${t}__aime25__critique.clusters.json; done
echo "$(date -u) fixup: rerunning AIME25 critique with 16k context" >> $LOG
bash $S/run_model.sh qwen3_4b_base Qwen/Qwen3-4B-Base hermes
bash $S/run_model.sh polyepo_500 /root/work/passk_eval/models/polyepo_500 hermes
cd /root/work
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.85 JUDGE_AITER=1 JUDGE_MAX_BATCHED=32768 nohup ./run_judge4b_cg.sh > $S/logs/judge_$g.log 2>&1 & done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MODEL=judge JUDGE_DISABLE_THINKING=1 JUDGE_MAX_CONCURRENCY=256 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=2048 PYTHONPATH=/root/work/polyepo_fast:$PYTHONPATH
cd /root/work/run
for f in $S/out/*.pkl; do [ -f ${f%.pkl}.clusters.json ] && continue; python $S/judge_teams.py $f ${f%.pkl}.clusters.json > $S/logs/judge_$(basename $f .pkl).log 2>&1; echo "$(date -u) judged $f" >> $LOG; done
pkill -f "[v]llm serve"; sleep 5
HIP_VISIBLE_DEVICES= python $S/score_board.py $S/out >> $LOG 2>&1
echo "$(date -u) FIXUP DONE" >> $LOG
