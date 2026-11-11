#!/bin/bash
# make run029.sh / serve029.sh for the vLLM 0.29 image rootfs and smoke-test it
bash /root/work/sync_comm/kill_servers.sh; pkill -f "^bash /root/work/sync_comm/async_rl/run_rl.sh"; pkill -f "rl_train.py"
cd /root/work/rootfs
python3 - <<PY
import json
for e in json.load(open("v029.config.json"))["config"]["Env"]:
    k, v = e.split("=", 1)
    if v: print(f"export {k}={v!r}")
PY
> v029.env
python3 - <<PY > v029.env
import json
for e in json.load(open("v029.config.json"))["config"]["Env"]:
    k, v = e.split("=", 1)
    if v: print(f"export {k}={v!r}")
PY
sed "s#v019#v029#g" run019.sh > run029.sh; sed "s#v019#v029#g" serve019.sh > serve029.sh; chmod +x run029.sh serve029.sh
grep -c v029 run029.sh serve029.sh
./run029.sh python -c "import sys, vllm, torch; print(sys.version.split()[0], vllm.__version__, torch.__version__, torch.cuda.device_count(), torch.cuda.get_device_name(0))" 2>&1 | tail -1
./run029.sh python -c "import transformers; print('transformers', transformers.__version__)" 2>&1 | tail -1
