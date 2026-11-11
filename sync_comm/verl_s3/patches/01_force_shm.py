import sys
f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/rollout/vllm_rollout/vllm_rollout.py"
s = open(f).read()
old = "        self.use_shm = not is_support_ipc()"
new = '        self.use_shm = os.environ.get("VERL_FORCE_SHM") == "1" or not is_support_ipc()'
if new not in s:
    assert old in s; s = s.replace(old, new); open(f, "w").write(s)
r = "/workspace/sync_comm/verl_s3/run_verl_s3.sh"
t = open(r).read()
if "VERL_FORCE_SHM" not in t:
    t = t.replace("export RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES=1", "export VERL_FORCE_SHM=1 RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES=1"); open(r, "w").write(t)
print("patched")
