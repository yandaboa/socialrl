#!/bin/bash
cd /root/work; source env.sh
JUDGE_GPUS=1 JUDGE_PORT=8100 JUDGE_GPU_UTIL=0.3 nohup ./run_judge4b.sh > logs/jb_eager.log 2>&1 &
JUDGE_GPUS=2 JUDGE_PORT=8101 JUDGE_GPU_UTIL=0.3 nohup ./run_judge4b_cg.sh > logs/jb_cg.log 2>&1 &
cd run
HIP_VISIBLE_DEVICES=0 SAVE=rollouts_256.json timeout 900 python profile_rollout.py cg 256 4096 > ../logs/prof_save.log 2>&1
grep RESULT ../logs/prof_save.log | cut -c1-120
for i in $(seq 1 80); do sleep 5; curl -s -m 2 http://127.0.0.1:8100/v1/models >/dev/null && curl -s -m 2 http://127.0.0.1:8101/v1/models >/dev/null && break; done
grep -c "EngineCore failed" ../logs/jb_eager.log ../logs/jb_cg.log
for url in 8100 8101; do for c in 32 128; do JUDGE_BASE_URL=http://127.0.0.1:$url/v1 CONC=$c timeout 900 python judge_bench2.py 2>&1 | grep RESULT; done; done
JUDGE_BASE_URL=http://127.0.0.1:8101/v1 CONC=128 SCHEMA=0 timeout 900 python judge_bench2.py 2>&1 | grep RESULT
echo BENCH_DONE
