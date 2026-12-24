#!/bin/bash
# Workstation check of trainer.py on two GPUs with the small model: two steps, a checkpoint, then a resume that must continue
# from the same weights and optimizer state. Usage: [SHARD=fsdp2|host] test_trainer.sh [MODEL_DIR]
P=${PY:-$HOME/.venvs/s3explore/bin/python}; M=${1:-$(ls -d ~/.cache/huggingface/hub/models--Qwen--Qwen3.5-0.8B/snapshots/*/)}; D=${TMP:-/tmp}/tpu_trainer_test; rm -rf $D; mkdir -p $D/io
cd "$(dirname "$(readlink -f "$0")")"
$P - <<PY
import random, torch
rng = random.Random(1)
for s in (1, 2, 3):
    items = [{"ids": [rng.randrange(1000, 200000) for _ in range(n)], "mask": [0] * 60 + [1] * (n - 60), "adv": rng.uniform(-.4, .4), "mini": i % 2} for i, n in enumerate(rng.choices([300, 700, 1200, 1800], k=16))]
    torch.save({"items": items, "n_mini": 2, "save": s == 2}, f"$D/io/batch_{s}.pt")
PY
mv $D/io/batch_3.pt $D/batch_3.pt
run() { PLAT=cuda timeout 900 $P -m torch.distributed.run --nproc_per_node=2 trainer.py --model $M --io $D/io --weights $D/weights --ckpt $D/ckpt --micro-tokens 4096 --len-step 512 --shard ${SHARD:-fsdp2} "$@" 2>&1 | grep "^\[trainer 0" & }
run; until [ -f $D/io/done_2.json ]; do sleep 2; done
cp $D/batch_3.pt $D/io/batch_3.pt; until [ -f $D/io/done_3.json ]; do sleep 2; done; touch $D/io/stop; wait
cp $D/io/done_3.json $D/done_3_straight.json; cp -r $D/weights $D/weights_straight; rm -f $D/io/stop $D/io/done_3.json $D/io/trainer_ready.json
run --resume $D/ckpt/resume_step_2 --start-step 2; until [ -f $D/io/done_3.json ]; do sleep 2; done; touch $D/io/stop; wait
$P - <<PY
import json, glob
from safetensors.torch import load_file
a, b = json.load(open("$D/done_3_straight.json")), json.load(open("$D/io/done_3.json"))
print("step 3 straight :", {k: round(a[k], 6) for k in ("loss", "approx_kl", "clipfrac", "grad_norm")})
print("step 3 resumed  :", {k: round(b[k], 6) for k in ("loss", "approx_kl", "clipfrac", "grad_norm")})
x = {}; y = {}
for f in glob.glob("$D/weights_straight/*.safetensors"): x.update(load_file(f))
for f in glob.glob("$D/weights/*.safetensors"): y.update(load_file(f))
d = max(float((x[k].float() - y[k].float()).abs().max()) for k in x)
print(f"exported weights after step 3: {len(x)} tensors, first name {sorted(x)[0]}, max abs difference straight vs resumed {d:.2e}")
PY
ls $D/ckpt; du -sh $D/ckpt/* | tr '\n' ' '
