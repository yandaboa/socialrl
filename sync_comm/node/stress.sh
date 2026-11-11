#!/bin/bash
pkill -f "^bash run_async_node.sh"; pkill -f "^python gen_async.py"; pkill -f "^/root/work/rootfs/proot"; sleep 5; pkill -9 -f "^VLLM::EngineCore"; pkill -9 -f EngineCore; sleep 3
rm -rf /root/.cache/vllm/torch_compile_cache; rm -f /root/work/sync_comm/out/qwen3p5_4b_v019__*.pkl.tmp
cd /root/work/rootfs && python3 - <<PY
s = open("serve019.sh").read()
if "VLLM_CACHE_ROOT" not in s:
    s = s.replace("HIP_VISIBLE_DEVICES=\$GPU VLLM_USE_V1=1", "HIP_VISIBLE_DEVICES=\$GPU VLLM_USE_V1=1 VLLM_CACHE_ROOT=/root/work/rootfs/vllm_cache_\$GPU")
    s = s.replace("--enable-prefix-caching", "\${PREFIX:---no-enable-prefix-caching}")
    open("serve019.sh", "w").write(s)
PY
grep -n "PREFIX\|CACHE_ROOT" serve019.sh
MODEL=Qwen/Qwen3.5-4B NAME=qwen3p5_4b_v019 GPU=0 PORT=8200 MAXSEQS=384 nohup ./serve019.sh > /root/work/sync_comm/logs/serve019_stress.log 2>&1 &
for i in $(seq 60); do sleep 10; curl -s -m 3 localhost:8200/v1/models >/dev/null && break; done; curl -s -m 3 localhost:8200/v1/models | head -c 60; echo
source /root/work/env.sh; cd /root/work/sync_comm
timeout 1500 python gen_async.py --model qwen3p5_4b_v019 --model-path Qwen/Qwen3.5-4B --tokenizer Qwen/Qwen3-4B-Base --urls http://127.0.0.1:8200/v1 --prompts /root/work/passk_eval/prompts.json --set math_500 --cond async --teams 2 --limit 40 --teams-inflight 40 --out /root/work/sync_comm/out/tests/_stress.pkl 2>&1 | grep -v Warning | tail -3
echo "faults: $(grep -c 'Memory access fault\|died unexpectedly' /root/work/sync_comm/logs/serve019_stress.log)  http500: $(grep -c ' 500 ' /root/work/sync_comm/logs/serve019_stress.log)"
