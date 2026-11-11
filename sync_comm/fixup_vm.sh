#!/bin/bash
# After run_vm4 finishes: rerun the AIME25 critique jobs whose revision turn was cut by the 8k/12k context window, re-judge and re-score them.
W=/home/ubuntu/work; S=/root/work/sync_comm; LOG=$W/sync_comm/logs/run.log
until grep -q "ALL DONE" $LOG; do sleep 60; done
cd $W/sync_comm
for t in qwen3p5_4b qwen3p5_4b_8k qwen3_4b; do rm -f out/${t}__aime25__critique.pkl out/${t}__aime25__critique.scores.json out/${t}__aime25__critique.clusters.json; done
echo "$(date -u) fixup: rerunning AIME25 critique with 20k context" >> $LOG
ex() { docker exec -e PROMPT_TOKENIZER=/root/work/models/polyepo_500 -e OUT=$S/out -e LOGS=$S/logs -e HF_HOME=/root/work/hf_cache -e MAXLEN=20480 -e CONDS=critique -e SETS="aime25:8" "$@"; }
ex -e NO_COMPILE_CFG=1 -e EXTRA="--reasoning-parser qwen3 --limit-mm-per-prompt {\"image\":0,\"video\":0}" vllm35 bash $S/run_model.sh qwen3p5_4b Qwen/Qwen3.5-4B qwen3_coder 0
ex -e NO_COMPILE_CFG=1 -e GEN_EXTRA="--solve-tokens 8192" -e EXTRA="--reasoning-parser qwen3 --limit-mm-per-prompt {\"image\":0,\"video\":0}" vllm35 bash $S/run_model.sh qwen3p5_4b_8k Qwen/Qwen3.5-4B qwen3_coder 0
ex polyepo bash $S/run_model.sh qwen3_4b Qwen/Qwen3-4B hermes 0
for g in 0 1 2 3; do docker exec -e JUDGE_GPUS=$g -e JUDGE_PORT=$((8100+g)) -e JUDGE_GPU_UTIL=0.6 polyepo bash -c "cd /root/work && nohup ./run_judge.sh > $S/logs/judge_$g.log 2>&1 &"; done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
docker exec -e JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1 -e JUDGE_MODEL=judge -e JUDGE_DISABLE_THINKING=1 -e JUDGE_MAX_CONCURRENCY=256 -e JUDGE_JSON_SCHEMA=1 -e JUDGE_MAX_TOKENS=2048 -e PYTHONPATH=/root/work/polyepo_fast -e HF_HOME=/root/work/hf_cache polyepo bash -c "cd $S && for f in out/*.pkl; do [ -f \${f%.pkl}.clusters.json ] && continue; python3 $S/judge_teams.py \$f \${f%.pkl}.clusters.json > logs/judge_\$(basename \$f .pkl).log 2>&1; echo \"\$(date -u) judged \$f\" >> $LOG; done"
docker exec polyepo bash -c "pkill -9 -f '[s]erved-model-name judge'; pkill -9 -f EngineCore; true"
docker exec -e HF_HOME=/root/work/hf_cache polyepo bash -c "cd $S && python3 $S/score_board.py $S/out >> $LOG 2>&1"
echo "$(date -u) FIXUP DONE" >> $LOG
