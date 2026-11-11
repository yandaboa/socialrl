f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/engine/fsdp/utils.py"
s = open(f).read()
old = "    if device_mesh.ndim == 1:\n        sharding_strategy = ShardingStrategy.FULL_SHARD\n        sharding_strategy = fsdp_strategy\n"
new = ("    import os as _os\n"
       "    if _os.environ.get(\"VERL_FSDP_STRATEGY\") == \"NO_SHARD\":\n"
       "        # [local patch] replicate params/grads/optimizer on every rank (DDP-like): no parameter all-gathers;\n"
       "        # gradients are all-reduced (once per mini-batch with use_no_sync_for_gradient_accumulation)\n"
       "        return ShardingStrategy.NO_SHARD\n" + old)
if "VERL_FSDP_STRATEGY" not in s:
    assert s.count(old) == 1
    s = s.replace(old, new, 1); open(f, "w").write(s)
print("ok")
