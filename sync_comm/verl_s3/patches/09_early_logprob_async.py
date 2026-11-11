"""Early old-log-probs under the async trainers: only at the first local update of a step.  With parameter_sync_step > 1
(separate_async) the trainer's weights at later local updates are no longer pi_old, so the hook must not run there
(_compute_old_log_prob restores pi_old itself).  Needs 08_early_logprob.py applied first."""
TB = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/trainer/ppo/v1/trainer_base.py"
t = open(TB).read()
old = '        if partition_id != "train":\n            return\n        new = finished_uids - self._early_uids\n'
if "[local patch 09]" not in t:
    assert t.count(old) == 1
    t = t.replace(old, '        if partition_id != "train" or getattr(self, "local_trigger_step", 0) != 0:  # [local patch 09]\n            return\n        new = finished_uids - self._early_uids\n', 1)
    open(TB, "w").write(t)
print("early logprob async guard ok")
