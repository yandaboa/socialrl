p = "/root/work/polyepo/verl/trainer/ppo/diversity_judge.py"; s = open(p).read()
old = '''            extra_body = {}
            if os.environ.get("JUDGE_DISABLE_THINKING", "0") == "1":
                extra_body["chat_template_kwargs"] = {"enable_thinking": False}
'''
new = '''            extra_body = {}
            if os.environ.get("JUDGE_DISABLE_THINKING", "0") == "1":
                extra_body["chat_template_kwargs"] = {"enable_thinking": False}
            # Optional strict JSON schema (vLLM structured outputs) guaranteeing keys "1".."n" exist.
            response_format = {"type": "json_object"}
            if os.environ.get("JUDGE_JSON_SCHEMA", "0") == "1":
                item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}},
                        "required": ["chain_of_thought", "cluster_id"]}
                schema = {"type": "object", "properties": {str(i): item for i in range(1, num_responses + 1)},
                          "required": [str(i) for i in range(1, num_responses + 1)]}
                response_format = {"type": "json_schema", "json_schema": {"name": "clusters", "schema": schema}}
'''
assert old in s; s = s.replace(old, new)
old2 = '''                response_format={"type": "json_object"},
                temperature=0.0,
                max_tokens='''
assert old2 in s; s = s.replace(old2, '''                response_format=response_format,
                temperature=0.0,
                max_tokens=''')
open(p, "w").write(s); print("patched judge schema")
