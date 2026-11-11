p = "/root/work/polyepo/verl/trainer/ppo/diversity_judge.py"; s = open(p).read()
old = "    MAX_CONCURRENT_REQUESTS = 32\n"; assert old in s
s = s.replace(old, '    MAX_CONCURRENT_REQUESTS = int(os.environ.get("JUDGE_MAX_CONCURRENCY", "32"))\n'); open(p, "w").write(s)
p = "/root/work/polyepo/verl/trainer/ppo/core_algos.py"; s = open(p).read()
old = '''    if api_jobs:
        with torch.no_grad():
            all_cluster_assignments = asyncio.run(fetch_all_cluster_assignments_async(api_jobs))
        metrics.update(cluster_diversity_metrics(api_jobs, all_cluster_assignments, id2indices, raw_scores))'''
new = '''    # (GRPO path) the judge is only used for logging diversity metrics here; allow skipping it to save compute.
    if api_jobs and os.environ.get("POLYEPO_SKIP_JUDGE_METRICS", "0") != "1":
        with torch.no_grad():
            all_cluster_assignments = asyncio.run(fetch_all_cluster_assignments_async(api_jobs))
        metrics.update(cluster_diversity_metrics(api_jobs, all_cluster_assignments, id2indices, raw_scores))'''
assert old in s; s = s.replace(old, new)
if "\nimport os\n" not in s: s = s.replace("import asyncio\n", "import asyncio\nimport os\n", 1)
assert "\nimport os\n" in s; open(p, "w").write(s)
p = "/root/work/polyepo/verl/trainer/main_ppo.py"; s = open(p).read()
assert '"HSA_"' in s; s = s.replace('"HSA_"', '"HSA_", "POLYEPO_"'); open(p, "w").write(s)
print("patched")
