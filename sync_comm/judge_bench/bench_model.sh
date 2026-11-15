#!/bin/bash
# Download, serve and benchmark one candidate judge on this pod.
# Usage: bench_model.sh MODEL GPUS PORT THINKMODES [EXTRA_VLLM_ARGS...]     e.g. bench_model.sh Qwen/Qwen3.5-9B 1 8201 "off on"
#   GPUS: comma list of GPU indices (one model replica spanning them);  THINKMODES: space list of off|on|na
# Results: /workspace/judge_bench/out/<tag>__<protocol>__<think>.jsonl(.summary);  server log: logs/<tag>.log;  status line appended to status.txt
set -u
B=/workspace/judge_bench; MODEL=$1; GPUS=$2; PORT=$3; THINK=$4; shift 4
TAG=$(echo "$MODEL" | tr '/' '_'); mkdir -p $B/out $B/logs; export HF_HOME=/workspace/hf_cache HF_HUB_DISABLE_PROGRESS_BARS=1
say() { echo "$(date -u +%H:%M:%S) $TAG $*" | tee -a $B/status.txt; }
PROTOS=${PROTOS:-"rubric strict cc pair"}
todo=0; for t in $THINK; do for p in strict pair; do [ -f $B/out/${TAG}__${p}__${t}.jsonl.summary ] || todo=1; done; done
[ $todo = 0 ] && { say "already done"; exit 0; }
say "download start"
hf download "$MODEL" --exclude "*.gguf" --exclude "*.onnx" --exclude "onnx/*" --exclude "original/*" --exclude "*.bin" --exclude "*.pth" --exclude "*.msgpack" --exclude "*.h5" > $B/logs/$TAG.dl.log 2>&1 || { say "DOWNLOAD FAILED: $(tail -1 $B/logs/$TAG.dl.log | cut -c1-200)"; exit 1; }
say "download done $(du -sh $HF_HOME/hub/models--$(echo "$MODEL" | sed 's#/#--#g') 2>/dev/null | cut -f1)"
NG=$(echo "$GPUS" | tr ',' '\n' | wc -l)
ok=0
for ATTN in "--attention-backend ROCM_AITER_UNIFIED_ATTN" ""; do      # fast ROCm attention first; fall back to the default if the model cannot start with it
  HIP_VISIBLE_DEVICES=$GPUS setsid nohup vllm serve "$MODEL" --served-model-name cand --host 127.0.0.1 --port $PORT --dtype bfloat16 --gpu-memory-utilization ${UTIL:-0.85} \
    --max-model-len ${MAXLEN:-32768} --max-num-seqs 128 --max-num-batched-tokens 65536 --enable-prefix-caching --tensor-parallel-size $NG $ATTN "$@" > $B/logs/$TAG.log 2>&1 &
  SP=$!
  for i in $(seq 1 ${BOOT_TRIES:-240}); do
    curl -s -m 5 http://127.0.0.1:$PORT/v1/models 2>/dev/null | grep -q cand && { ok=1; break; }
    kill -0 $SP 2>/dev/null || break; sleep 10; done
  [ $ok = 1 ] && break
  say "server did not start with '$ATTN': $(grep -E "Error|Exception" $B/logs/$TAG.log | tail -1 | cut -c1-200)"; kill -KILL -$SP 2>/dev/null; sleep 5
done
if [ $ok = 1 ]; then
  say "server up (${ATTN:-default attention})"
  # warm-up + a tiny sanity call so compile time is not counted in throughput
  python3 $B/run_judge.py --base-url http://127.0.0.1:$PORT/v1 --model cand --protocol cc --think $(echo $THINK | cut -d' ' -f1) --items $B/items.jsonl --out $B/logs/$TAG.warm.jsonl --limit 16 > /dev/null 2>&1
  for t in $THINK; do
    PL=$PROTOS; [ $t = on ] && PL=${PROTOS_ON:-"strict cc pair"}
    for p in $PL; do
    o=$B/out/${TAG}__${p}__${t}.jsonl; [ -f $o.summary ] && continue
    timeout ${RUN_TIMEOUT:-2400} python3 $B/run_judge.py --base-url http://127.0.0.1:$PORT/v1 --model cand --protocol $p --think $t --items $B/items.jsonl --out $o --concurrency ${CONC:-64} > $B/logs/${TAG}__${p}__${t}.txt 2>&1
    say "$p/$t: $(tail -1 $B/logs/${TAG}__${p}__${t}.txt | cut -c1-260)"
    curl -s -m 5 http://127.0.0.1:$PORT/v1/models 2>/dev/null | grep -q cand || { say "SERVER DIED during $p/$t: $(grep -E "RuntimeError|Error:" $B/logs/$TAG.log | tail -1 | cut -c1-240)"; mv $o.summary $o.failed 2>/dev/null; break 2; }
  done; done
else
  say "SERVER FAILED: $(grep -E "Error|error|Exception" $B/logs/$TAG.log | tail -2 | cut -c1-300 | tr '\n' ' ')"
fi
kill -TERM -$SP 2>/dev/null; sleep 8; kill -KILL -$SP 2>/dev/null; sleep 4
[ "${KEEP:-0}" = 1 ] || case "$MODEL" in Qwen/Qwen3-4B-Instruct-2507|Qwen/Qwen3.5-4B|Qwen/Qwen3.5-4B-Base|Qwen/Qwen3-4B-Base) ;; *) rm -rf $HF_HOME/hub/models--$(echo "$MODEL" | sed 's#/#--#g');; esac
say "finished"
