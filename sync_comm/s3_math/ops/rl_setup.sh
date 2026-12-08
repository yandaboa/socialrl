#!/bin/bash
# On the pod, once: verl 0.9.1 venv with the verl_s3 patches (same versions as the earlier math RL runs) for RL from an SFT
# checkpoint. Code is expected at /workspace/sync_comm; models are already under /workspace/models (ops/pod_setup.sh).
mkdir -p /workspace/s3verl /workspace/ckpt && cd /workspace/s3verl && python3 -m venv --system-site-packages venv && . venv/bin/activate
mkdir -p pkgs && (cd pkgs && pip download -q --no-deps verl==0.9.1)
pip install -q --no-deps pkgs/verl-0.9.1-py3-none-any.whl
pip install -q "ray[default]==2.60.0" "tensordict==0.10.0" codetiming==1.4.0 hydra-core==1.3.8 torchdata==0.11.0 pylatexenc==2.11 dill==0.4.1 pybind11==3.0.4 tensorboard==2.21.0 wandb==0.31.0
pip install -q "TransferQueue==0.1.12" pyzmq==27.2.0 msgspec==0.22.0 fastapi==0.136.3 uvicorn==0.54.0 cachetools==7.2.3 mathruler==0.1.0
python3 -c "import datasets, peft, accelerate" 2>/dev/null || pip install -q datasets peft accelerate     # missing from the CUDA vLLM image (the ROCm image has them)
deactivate
python3 -m pip install -q --no-deps --break-system-packages fla-core==0.6.0 flash-linear-attention==0.6.0 math-verify==0.9.0 latex2sympy2_extended==1.11.0 antlr4-python3-runtime==4.13.2
. /workspace/s3verl/venv/bin/activate
cd /workspace/sync_comm/verl_s3/patches && for p in 0*.py 1*.py; do printf "%s: " $p; python3 $p 2>&1 | tail -1; done
cp /workspace/sync_comm/verl_s3/patches/{launch_run.sh,watchdog_run.sh,stop_run.sh,status_run.py} /workspace/s3verl/ 2>/dev/null
python3 -c "import verl, torch, vllm, transformers, ray, tensordict, transfer_queue, pandas, fla; print('VERSIONS', verl.__version__, torch.__version__, vllm.__version__, transformers.__version__, ray.__version__)"
echo SETUP_DONE
