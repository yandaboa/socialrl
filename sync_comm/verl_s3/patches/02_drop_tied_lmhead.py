f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/rollout/vllm_rollout/utils.py"
s = open(f).read()
old = "                if param_updates:\n                    for model in self._iter_all_models():\n                        if peft_config is None:"
new = ("                if param_updates and os.environ.get(\"VERL_DROP_TIED_LMHEAD\") == \"1\":\n"
       "                    # tied to embed_tokens in vLLM; loading it in a bucket without the embedding raises in vLLM>=0.32\n"
       "                    param_updates = [(n, t) for n, t in param_updates if not n.endswith(\"lm_head.weight\")]\n" + old)
if "VERL_DROP_TIED_LMHEAD" not in s:
    assert s.count(old) == 1; s = s.replace(old, new); open(f, "w").write(s)
assert "\nimport os" in s
r = "/workspace/sync_comm/verl_s3/run_verl_s3.sh"
t = open(r).read()
if "VERL_DROP_TIED_LMHEAD" not in t:
    t = t.replace("export VERL_FORCE_SHM=1 ", "export VERL_FORCE_SHM=1 VERL_DROP_TIED_LMHEAD=1 "); open(r, "w").write(t)
print("patched", "VERL_DROP_TIED_LMHEAD" in open(r).read())
