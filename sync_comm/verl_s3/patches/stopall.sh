#!/bin/bash
# stop our verl run (if any) and our judge/test vLLM servers
for p in $(pgrep -f "verl[.]trainer[.]main_ppo") $(pgrep -f "run_verl_s3[.]sh"); do kill $p 2>/dev/null; done
for p in $(pgrep -f "vllm serve Qwen/Qwen3-4B-Instruct-2507 --served-model-name judge") $(pgrep -f "vllm serve Qwen/Qwen3.5-4B --served-model-name policy"); do kill $p 2>/dev/null; done
. /workspace/s3verl/venv/bin/activate; ray stop --force >/dev/null 2>&1; sleep 10; rm -f /dev/shm/verl_weights_*
rocm-smi --showmemuse | grep VRAM
