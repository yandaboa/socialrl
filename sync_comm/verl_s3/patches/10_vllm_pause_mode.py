"""verl 0.9.1 calls AsyncLLM.pause_generation(wait_for_inflight_requests=False, ...); vLLM 0.32 takes mode='abort'|'wait'|'keep'.
Needed by the async trainers (colocate_async / separate_async), which abort in-flight requests around weight updates.
VERL_PAUSE_MODE (default abort) selects the vLLM mode; 'keep' freezes requests in the queue instead of aborting them."""
F = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/rollout/vllm_rollout/vllm_async_server.py"
s = open(F).read()
old = "            await self.engine.pause_generation(\n                wait_for_inflight_requests=False,\n                clear_cache=reset_prefix_cache,\n            )\n"
if "VERL_PAUSE_MODE" not in s:
    assert s.count(old) == 1
    s = s.replace(old, '            await self.engine.pause_generation(  # [local patch 10] vLLM 0.32 signature\n                mode=os.environ.get("VERL_PAUSE_MODE", "abort"),\n                clear_cache=reset_prefix_cache,\n            )\n', 1)
    assert "\nimport os\n" in s
    open(F, "w").write(s)
print("pause mode patch ok")
