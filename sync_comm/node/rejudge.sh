#!/bin/bash
# re-cluster given pkls with a larger judge output budget. usage: rejudge.sh MAXTOK PKL...
MAXTOK=$1; shift
export JUDGE_EXTRA="--max-model-len 65536"
S=/root/work/sync_comm; LOGS=$S/logs; source /root/work/env.sh; cd /root/work
pkill -f "[v]llm serve"; sleep 3
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.85 JUDGE_AITER=1 JUDGE_MAX_BATCHED=32768 nohup ./run_judge4b_cg.sh > $LOGS/judge_$g.log 2>&1 & done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MODEL=judge JUDGE_DISABLE_THINKING=1 JUDGE_MAX_CONCURRENCY=256 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=$MAXTOK PYTHONPATH=/root/work/polyepo_fast:$PYTHONPATH
cd /root/work/run
for f in "$@"; do python $S/judge_teams.py $f ${f%.pkl}.clusters.json > $LOGS/rejudge_$(basename $f .pkl).log 2>&1; echo "rejudged $f"; done
pkill -f "[v]llm serve"; echo REJUDGE DONE
