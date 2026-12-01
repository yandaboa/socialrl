#!/bin/bash
# On the pod, once: download the base model, run the validation tests, regenerate the demonstration data from the frozen seeds and
# check it is byte-identical to the copy generated on the local PC (hashes in data/summary.local.json).
# The stock image already has torch (ROCm), transformers and vLLM; nothing is installed.
cd /workspace/s3_explore && export HF_HOME=/workspace/hf_cache HF_XET_HIGH_PERFORMANCE=1 TOKENIZERS_PARALLELISM=false
hf download Qwen/Qwen3-1.7B > /dev/null 2>&1 || { echo MODEL_FAIL; exit 1; }
SNAP=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3-1.7B/snapshots/* | head -1); mkdir -p /workspace/s3x; ln -sfn $SNAP /workspace/s3x/base
echo "base model: $SNAP"
python3 test_explore.py --tokenizer /workspace/s3x/base 2>&1 | tail -16
python3 gen_demos.py --tokenizer /workspace/s3x/base --out /workspace/s3x/data > /workspace/s3x/gen_demos.log 2>&1
python3 - <<'PY'
import json
a = json.load(open("/workspace/s3x/data/demos/summary.json")); b = json.load(open("data/summary.local.json"))
same = a["files"] == b["files"] and a["tokens"] == b["tokens"]
print("tokenizer.json sha", a["tokenizer_json_sha256"], "(local copy:", b["tokenizer_json_sha256"] + ")")
print("DATA_IDENTICAL_TO_LOCAL" if same else "DATA_DIFFERS_FROM_LOCAL", {k: (a["files"][k], b["files"][k]) for k in a["files"] if a["files"][k] != b["files"][k]})
PY
echo SETUP_DONE
