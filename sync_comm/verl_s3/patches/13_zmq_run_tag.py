"""Several independent verl runs on one host (one per GPU): make the weight-sync IPC socket unique per run.
verl names the socket /tmp/rl-colocate-zmq-<ray job id>-replica-R-rank-K.sock, but every separately started local Ray cluster
gives its first job the same id (01000000), so two runs that sync weights at the same moment share one socket: the
receiver of one run can read the other run's message (seen Nov 30 2026 as KeyError 'name' in receive_weights; it could
also deliver another run's weights silently). With VERL_ZMQ_TAG set (ops/launch.sh sets it to the run name) the tag is
appended to the job id on both the sender and the receiver side."""
import os
D = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/rollout/vllm_rollout/"
for f, old, new in [
    ("vllm_rollout.py", "        job_id = ray.get_runtime_context().get_job_id()\n", '        job_id = ray.get_runtime_context().get_job_id() + os.environ.get("VERL_ZMQ_TAG", "")\n'),
    ("vllm_async_server.py", '        os.environ["VERL_RAY_JOB_ID"] = ray.get_runtime_context().get_job_id()\n', '        os.environ["VERL_RAY_JOB_ID"] = ray.get_runtime_context().get_job_id() + os.environ.get("VERL_ZMQ_TAG", "")\n'),
]:
    s = open(D + f).read()
    if "VERL_ZMQ_TAG" in s:
        print(f, "already patched"); continue
    assert s.count(old) == 1, (f, s.count(old))
    if "\nimport os\n" not in s and not s.startswith("import os"):
        s = s.replace("\nimport ", "\nimport os\nimport ", 1)
    open(D + f, "w").write(s.replace(old, new)); print(f, "patched")
