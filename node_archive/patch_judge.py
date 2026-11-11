p = "/root/work/polyepo/verl/trainer/ppo/diversity_judge.py"
s = open(p).read()
old_client = '''    client = AsyncOpenAI(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key=os.environ.get('GEMINI_API_KEY'),
    )'''
new_client = '''    # Judge endpoint is configurable via env (defaults preserve the original Gemini setup).
    client = AsyncOpenAI(
        base_url=os.environ.get("JUDGE_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
        api_key=os.environ.get("JUDGE_API_KEY", os.environ.get('GEMINI_API_KEY', "EMPTY")),
    )'''
assert old_client in s
s = s.replace(old_client, new_client)
old_call = '''            completion = await client.chat.completions.create(
                model="gemini-2.0-flash", # or your preferred model
                messages=[{"role": "user", "content": full_prompt}],
                response_format={"type": "json_object"},
                temperature=0.0,
            )'''
new_call = '''            extra_body = {}
            if os.environ.get("JUDGE_DISABLE_THINKING", "0") == "1":
                extra_body["chat_template_kwargs"] = {"enable_thinking": False}
            completion = await client.chat.completions.create(
                model=os.environ.get("JUDGE_MODEL", "gemini-2.0-flash"), # or your preferred model
                messages=[{"role": "user", "content": full_prompt}],
                response_format={"type": "json_object"},
                temperature=0.0,
                max_tokens=int(os.environ.get("JUDGE_MAX_TOKENS", "4096")),
                extra_body=extra_body,
            )'''
assert old_call in s
s = s.replace(old_call, new_call)
open(p, "w").write(s)
print("patched diversity_judge.py")
