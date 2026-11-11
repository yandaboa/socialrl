#!/bin/bash
cd /root/work/rootfs
for i in $(seq 12); do
  python3 pull.py rocm/vllm rocm10.1.0_ubuntu24.04_py3.14-pytorch_2.13.0_vllm-0.29.0 /root/work/rootfs/v029 >> pull029.log 2>&1 && break
  echo "pull attempt $i failed, retrying" >> pull029.log; sleep 5
done
tail -1 pull029.log; touch v029/.complete
source /root/work/env.sh
python -c "from huggingface_hub import snapshot_download; print(snapshot_download('Qwen/Qwen3.5-4B'))" 2>&1 | tail -1
./run029.sh python -c "import vllm, torch; print('vllm import ok, gpus', torch.cuda.device_count())" 2>&1 | tail -1
echo SETUP2 DONE
