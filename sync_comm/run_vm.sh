#!/bin/bash
# B300 VM orchestrator (run on the HOST): Qwen3.5-4B in the vllm35 container, Qwen3-4B in polyepo, then judge + score.
W=/home/ubuntu/work; S=/root/work/sync_comm; LOG=$W/sync_comm/logs/run.log
ex() { docker exec -e PROMPT_TOKENIZER=/root/work/models/polyepo_500 -e OUT=$S/out -e LOGS=$S/logs -e HF_HOME=/root/work/hf_cache "$@"; }
# 1. Qwen3.5-4B, thinking off
ex -e NO_COMPILE_CFG=1 -e EXTRA="--reasoning-parser qwen3 --limit-mm-per-prompt {\"image\":0,\"video\":0}" vllm35 bash $S/run_model.sh qwen3p5_4b Qwen/Qwen3.5-4B qwen3_coder 0
# 2. Qwen3-4B (post-trained), thinking off
ex polyepo bash $S/run_model.sh qwen3_4b Qwen/Qwen3-4B hermes 0
# 3. Qwen3-4B-Base and Poly-EPO step 500 (also queued on the MI355X node; whichever finishes first, files are skipped if present)
ex polyepo bash $S/run_model.sh qwen3_4b_base Qwen/Qwen3-4B-Base hermes
ex polyepo bash $S/run_model.sh polyepo_500 /root/work/models/polyepo_500 hermes
# 4. Qwen3.5-4B thinking ON, larger budgets, AIME25 only
ex -e NO_COMPILE_CFG=1 -e MAXLEN=20480 -e SETS="aime25:8" -e GEN_EXTRA="--r1-tokens 6144 --solve-tokens 12288" -e EXTRA="--reasoning-parser qwen3 --limit-mm-per-prompt {\"image\":0,\"video\":0}" vllm35 bash $S/run_model.sh qwen3p5_4b_think Qwen/Qwen3.5-4B qwen3_coder 1
echo "$(date -u) sampling done; judging" >> $LOG
# judges (Qwen3-4B-Instruct-2507, same prompt/parser as training)
for g in 0 1 2 3; do docker exec -e JUDGE_GPUS=$g -e JUDGE_PORT=$((8100+g)) -e JUDGE_GPU_UTIL=0.6 polyepo bash -c "cd /root/work && nohup ./run_judge.sh > $S/logs/judge_$g.log 2>&1 &"; done
for i in $(seq 90); do sleep 10; ok=1; for g in 0 1 2 3; do curl -s -m 5 localhost:$((8100+g))/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; done
docker exec -e JUDGE_BASE_URL=http://127.0.0.1:8100/v1,http://127.0.0.1:8101/v1,http://127.0.0.1:8102/v1,http://127.0.0.1:8103/v1 -e JUDGE_MODEL=judge -e JUDGE_DISABLE_THINKING=1 -e JUDGE_MAX_CONCURRENCY=256 -e JUDGE_JSON_SCHEMA=1 -e JUDGE_MAX_TOKENS=2048 -e PYTHONPATH=/root/work/polyepo_fast -e HF_HOME=/root/work/hf_cache polyepo bash -c "cd $S && for f in out/*.pkl; do case \$f in *smoke*) continue;; esac; [ -f \${f%.pkl}.clusters.json ] && continue; python3 $S/judge_teams.py \$f \${f%.pkl}.clusters.json > logs/judge_\$(basename \$f .pkl).log 2>&1; echo \"\$(date -u) judged \$f\" >> $LOG; done"
docker exec polyepo bash -c "pkill -f '[s]erved-model-name judge'"
docker exec -e HF_HOME=/root/work/hf_cache polyepo bash -c "cd $S && rm -f out/smoke*; python3 $S/score_board.py $S/out >> $LOG 2>&1"
echo "$(date -u) ALL DONE" >> $LOG
