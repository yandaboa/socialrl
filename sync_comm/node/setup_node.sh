#!/bin/bash
# Rebuild the Qwen3.5 serving environment on the MI355X node: rocm/vllm 0.29 image rootfs under proot + model download.
set -x
mkdir -p /root/work/rootfs /root/work/sync_comm/out /root/work/sync_comm/logs
cd /root/work/rootfs
[ -x proot ] || { curl -sL -m 300 -o proot https://proot.gitlab.io/proot/bin/proot && chmod +x proot; }
./proot --version 2>&1 | head -1
if [ ! -f v029.layer32.tar.extracted ] && [ ! -f v029/.complete ]; then
  python3 pull.py rocm/vllm rocm10.1.0_ubuntu24.04_py3.14-pytorch_2.13.0_vllm-0.29.0 /root/work/rootfs/v029 > pull029.log 2>&1 && touch v029/.complete
fi
tail -1 pull029.log
python3 - > v029.env <<PY
import json
for e in json.load(open("v029.config.json"))["config"]["Env"]:
    k, v = e.split("=", 1)
    if v: print(f"export {k}={v!r}")
PY
cat > run029.sh <<'RS'
#!/bin/bash
source /root/work/rootfs/v029.env
[ -n "$EXTRA_PYTHONPATH" ] && export PYTHONPATH=$EXTRA_PYTHONPATH:$PYTHONPATH
export HF_HOME=/root/work/hf_cache HUGGINGFACE_HUB_CACHE=/root/work/hf_cache/hub HF_HUB_OFFLINE=1
exec /root/work/rootfs/proot -r /root/work/rootfs/v029 -b /dev -b /proc -b /sys -b /etc/resolv.conf -b /etc/hosts -b /root/work -b /tmp -w /root/work "$@"
RS
cat > serve029.sh <<'SS'
#!/bin/bash
# env: MODEL NAME GPU PORT PARSER UTIL MAXLEN MAXSEQS EXTRA PREFIX
source /root/work/rootfs/v029.env
[ -n "$EXTRA_PYTHONPATH" ] && export PYTHONPATH=$EXTRA_PYTHONPATH:$PYTHONPATH
export HF_HOME=/root/work/hf_cache HUGGINGFACE_HUB_CACHE=/root/work/hf_cache/hub HF_HUB_OFFLINE=1 HIP_VISIBLE_DEVICES=$GPU VLLM_USE_V1=1 VLLM_CACHE_ROOT=/root/work/rootfs/vllm_cache_$GPU
exec /root/work/rootfs/proot -r /root/work/rootfs/v029 -b /dev -b /proc -b /sys -b /etc/resolv.conf -b /etc/hosts -b /root/work -b /tmp -w /root/work \
  vllm serve $MODEL --served-model-name ${NAME:-m} --host 127.0.0.1 --port $PORT --dtype bfloat16 \
  --gpu-memory-utilization ${UTIL:-0.85} --max-model-len ${MAXLEN:-16384} --max-num-seqs ${MAXSEQS:-128} --max-num-batched-tokens 2048 \
  --enable-auto-tool-choice --tool-call-parser ${PARSER:-qwen3_coder} ${PREFIX:---enable-prefix-caching} --seed ${SEED:-0} ${EXTRA:-}
SS
chmod +x run029.sh serve029.sh
source /root/work/env.sh
python -c "from huggingface_hub import snapshot_download; print(snapshot_download('Qwen/Qwen3.5-4B'))" 2>&1 | tail -1
./run029.sh python -c "import vllm, torch; print('vllm', vllm.__version__, 'gpus', torch.cuda.device_count())" 2>&1 | tail -1
echo SETUP DONE
