export R=/usr/local/lib/python3.12/dist-packages/_rocm_sdk_devel
export ROCM_HOME=$R ROCM_PATH=$R HIP_PATH=$R
export PATH=$R/bin:$PATH
export VLLM_TARGET_DEVICE=rocm PYTORCH_ROCM_ARCH=gfx950
export HF_HOME=/root/work/hf_cache HUGGINGFACE_HUB_CACHE=/root/work/hf_cache/hub
export RAY_TMPDIR=/tmp/ray PYTHONUNBUFFERED=1
source /root/work/polyepo_env/bin/activate
export FLASH_ATTENTION_TRITON_AMD_ENABLE=TRUE
export HSA_NO_SCRATCH_RECLAIM=1
