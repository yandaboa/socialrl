#!/bin/bash
bash /root/work/sync_comm/kill_servers.sh
MODEL=Qwen/Qwen3.5-4B NAME=qwen3p5_4b_v029 GPU=0 PORT=8200 MAXSEQS=128 nohup /root/work/rootfs/serve029.sh > /root/work/sync_comm/logs/serve029_smoke.log 2>&1 &
for i in $(seq 90); do sleep 10; curl -s -m 3 localhost:8200/v1/models >/dev/null && break; done; curl -s -m 3 localhost:8200/v1/models | head -c 80; echo
cd /root/work/sync_comm
timeout 1500 /root/work/rootfs/run029.sh python /root/work/sync_comm/gen_s3.py --model qwen3p5_4b_v029 --model-path Qwen/Qwen3.5-4B --tokenizer Qwen/Qwen3-4B-Base --urls http://127.0.0.1:8200/v1 --prompts /root/work/passk_eval/prompts.json --set math_500 --cond s3 --teams 1 --n 8 --limit 3 --out /root/work/sync_comm/out/_smoke_s3.pkl 2>&1 | grep -v -i warn | tail -4
/root/work/rootfs/run029.sh python /root/work/sync_comm/s3_stats.py /root/work/sync_comm/out/_smoke_s3.pkl 2>&1 | grep -v -i warn
