#!/bin/bash
# Inside the container: verl deps on top of the vLLM image, then a GPU smoke test.
set -e
cd /root/work
python3 -c "import torch, vllm; print('torch', torch.__version__, 'vllm', vllm.__version__, 'cc', torch.cuda.get_device_capability(0))"
pip install -q "ray[default]" "tensordict>=0.8,<0.11" codetiming hydra-core omegaconf math-verify==0.9.0 peft accelerate datasets pyarrow dill wandb pylatexenc liger-kernel "pybind11" 2>&1 | tail -2
# flash-attn (needed by verl's remove-padding path); prebuilt wheel for this torch/cuda, fall back to a source build in the background if none matches
python3 - <<'PY'
import subprocess, sys, torch
tv = ".".join(torch.__version__.split("+")[0].split(".")[:2]); cu = torch.version.cuda.replace(".", "")[:2]
cands = [f"https://github.com/Dao-AILab/flash-attention/releases/download/v2.8.3/flash_attn-2.8.3+cu12torch{tv}cxx11abiTRUE-cp312-cp312-linux_x86_64.whl",
         f"https://github.com/Dao-AILab/flash-attention/releases/download/v2.8.3/flash_attn-2.8.3+cu12torch{tv}cxx11abiFALSE-cp312-cp312-linux_x86_64.whl"]
for c in cands:
    if subprocess.run([sys.executable, "-m", "pip", "install", "-q", c]).returncode == 0:
        print("installed", c); break
else:
    print("NO PREBUILT FLASH-ATTN WHEEL MATCHED")
PY
python3 -c "import flash_attn, torch; from flash_attn import flash_attn_varlen_func; q=torch.randn(64,8,128,device='cuda',dtype=torch.bfloat16); cu=torch.tensor([0,64],device='cuda',dtype=torch.int32); print('flash_attn', flash_attn.__version__, flash_attn_varlen_func(q,q,q,cu,cu,64,64,causal=True).shape)"
echo CONTAINER_SETUP_OK
