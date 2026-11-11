p = "/root/work/polyepo/verl/trainer/ppo/diversity_judge.py"; s = open(p).read()
old = '''    client = AsyncOpenAI(
        base_url=os.environ.get("JUDGE_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
        api_key=os.environ.get("JUDGE_API_KEY", os.environ.get('GEMINI_API_KEY', "EMPTY")),
    )'''
new = '''    # JUDGE_BASE_URL may be a comma-separated list of replicas; jobs are assigned round-robin.
    _urls = os.environ.get("JUDGE_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").split(",")
    _clients = [AsyncOpenAI(base_url=u.strip(), api_key=os.environ.get("JUDGE_API_KEY", os.environ.get('GEMINI_API_KEY', "EMPTY"))) for u in _urls]
    client = _clients[0]'''
assert old in s; s = s.replace(old, new)
old2 = '''            tasks.append(
                async_get_cluster_assignments(
                    client,'''
new2 = '''            tasks.append(
                async_get_cluster_assignments(
                    _clients[len(tasks) % len(_clients)],'''
assert old2 in s; s = s.replace(old2, new2)
old3 = "        await client.close()"
assert old3 in s; s = s.replace(old3, "        for _c in _clients:\n            await _c.close()")
open(p, "w").write(s); print("patched multi-replica judge")
