#!/bin/bash
# stop-mode async client against a prefix-caching server: GPU 0, 40 problems x 2 teams, 40 teams in flight
bash /root/work/sync_comm/kill_servers.sh
G=0; P=8200; L=/root/work/sync_comm/logs/stress3.log
MODEL=Qwen/Qwen3.5-4B NAME=qwen3p5_4b_v019 GPU=$G PORT=$P MAXSEQS=384 PREFIX=--enable-prefix-caching nohup /root/work/rootfs/serve019.sh > $L 2>&1 &
for i in $(seq 80); do sleep 10; curl -s -m 3 localhost:$P/v1/models >/dev/null && break; done
source /root/work/env.sh; cd /root/work/sync_comm
timeout 1500 python gen_async.py --model qwen3p5_4b_v019 --model-path Qwen/Qwen3.5-4B --tokenizer Qwen/Qwen3-4B-Base --urls http://127.0.0.1:$P/v1 --prompts /root/work/passk_eval/prompts.json --set math_500 --cond async --teams 2 --limit 40 --teams-inflight 40 --boundary stop --out /root/work/sync_comm/out/tests/_stress3.pkl 2>&1 | grep -v Warning | tail -2
echo "stop-mode faults: $(grep -c 'Memory access fault\|died unexpectedly' $L)  http500: $(grep -c ' 500 ' $L) requests: $(grep -c '200 OK' $L)"
cd /root/work/run; python /root/work/sync_comm/restart_rate.py /root/work/sync_comm/out/tests/_stress3.pkl 2>&1 | grep -v Warning
