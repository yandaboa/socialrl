#!/bin/bash
# Cluster VM pickles that the VM's judge did not get to (passed as args, in /root/work/sync_comm/out_vm) with the node's judges.
source /root/work/env.sh
S=/root/work/sync_comm; cd /root/work
for g in 0 1 2 3; do JUDGE_GPUS=$g JUDGE_PORT=$((8100+g)) JUDGE_GPU_UTIL=0.85 JUDGE_AITER=1 JUDGE_MAX_BATCHED=32768 nohup ./run_judge4b_cg.sh > $S/logs/judge_x$g.log 2>&1 & done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
export JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1
export JUDGE_MODEL=judge JUDGE_DISABLE_THINKING=1 JUDGE_MAX_CONCURRENCY=256 JUDGE_JSON_SCHEMA=1 JUDGE_MAX_TOKENS=2048 PYTHONPATH=/root/work/polyepo_fast:$PYTHONPATH
cd /root/work/run
for f in "$@"; do [ -f ${f%.pkl}.clusters.json ] && continue; python $S/judge_teams.py $f ${f%.pkl}.clusters.json > $S/logs/judge_x_$(basename $f .pkl).log 2>&1; echo "$(date -u) judged $f" >> $S/logs/judge_extra.log; done
pkill -f "[v]llm serve"; echo "$(date -u) EXTRA JUDGE DONE" >> $S/logs/judge_extra.log
