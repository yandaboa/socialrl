"""verl 0.9.1 trainer_separate_async: logger.info(..., flush=True) raises TypeError when hybrid_engine=False."""
import re
F = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/trainer/ppo/v1/trainer_separate_async.py"
s = open(F).read()
n = len(re.findall(r",\n\s*flush=True,\n", s))
s2 = re.sub(r",\n(\s*)flush=True,\n", ",\n", s)
open(F, "w").write(s2)
print("removed", n, "flush kwargs; remaining:", s2.count("flush=True"))
