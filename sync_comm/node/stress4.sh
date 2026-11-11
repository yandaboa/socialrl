#!/bin/bash
# usage: stress4.sh VER(019|029) GPU MAXSEQS BATCHED TI   -> async stop-mode stress on one server; prints bang rate / faults
V=$1; G=$2; MS=$3; MB=$4; TI=$5; P=$((8200+G)); L=/root/work/sync_comm/logs/stress4_${V}_$G.log
MODEL=Qwen/Qwen3.5-4B NAME=policy GPU=$G PORT=$P MAXSEQS=$MS EXTRA="--max-num-batched-tokens $MB" PREFIX=--enable-prefix-caching nohup /root/work/rootfs/serve$V.sh > $L 2>&1 &
for i in $(seq 90); do sleep 10; curl -s -m 3 localhost:$P/v1/models >/dev/null && break; done
cd /root/work/sync_comm; t0=$(date +%s)
/root/work/rootfs/run$V.sh python /root/work/sync_comm/gen_async.py --model policy --model-path Qwen/Qwen3.5-4B --tokenizer Qwen/Qwen3-4B-Base --urls http://127.0.0.1:$P/v1 --prompts /root/work/passk_eval/prompts.json --set math_500 --cond async --teams 2 --limit 40 --teams-inflight $TI --boundary stop --out /root/work/sync_comm/out/tests/_s4_${V}_$G.pkl 2>&1 | grep -v -i warn | tail -1
/root/work/rootfs/run$V.sh python - <<PY
import pickle
d = pickle.load(open("/root/work/sync_comm/out/tests/_s4_${V}_$G.pkl","rb")); texts=[t for r in d for t in r["texts"]]; fin=[x for r in d for x in r["finish"]]
print("V=$V GPU=$G MAXSEQS=$MS BATCHED=$MB TI=$TI: bang %.3f cut %.3f err %.3f mean chars %d" % (sum(t.rstrip().endswith("!!!!!") for t in texts)/len(texts), sum(x=="length" for x in fin)/len(fin), sum(x=="error" for x in fin)/len(fin), sum(map(len,texts))//len(texts)))
PY
echo "V=$V GPU=$G faults: $(grep -c 'Memory access fault\|died unexpectedly' $L) http500: $(grep -c ' 500 ' $L) secs: $(( $(date +%s) - t0 ))"
pkill -f "^/root/work/rootfs/proot.*--port $P"; sleep 3
