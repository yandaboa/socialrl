import re
# 1) rollout: make sleep mode optional (vllm 0.11 has no sleep mode on ROCm)
p = "/root/work/polyepo/verl/workers/rollout/vllm_rollout/vllm_rollout_spmd.py"
s = open(p).read()
assert "enable_sleep_mode=True," in s
s = s.replace("enable_sleep_mode=True,", 'enable_sleep_mode=(os.environ.get("VERL_VLLM_SLEEP", "1") == "1"),', 1)
old = "        self.inference_engine.sleep(level=1)\n\n        kwargs = dict("
assert old in s
s = s.replace(old, '        if os.environ.get("VERL_VLLM_SLEEP", "1") == "1":\n            self.inference_engine.sleep(level=1)\n\n        kwargs = dict(', 1)
open(p, "w").write(s)
# 2) sharding manager: guard wake_up / sleep
p = "/root/work/polyepo/verl/workers/sharding_manager/fsdp_vllm.py"
s = open(p).read()
old1 = '''                if "tags" in inspect.signature(self.inference_engine.wake_up).parameters:
                    self.inference_engine.wake_up(tags=["weights"])
                else:
                    self.inference_engine.wake_up()
'''
new1 = '''                if _SLEEP_ENABLED and "tags" in inspect.signature(self.inference_engine.wake_up).parameters:
                    self.inference_engine.wake_up(tags=["weights"])
                elif _SLEEP_ENABLED:
                    self.inference_engine.wake_up()
'''
assert old1 in s; s = s.replace(old1, new1, 1)
old2 = '''                if "tags" in inspect.signature(self.inference_engine.wake_up).parameters:
                    self.inference_engine.wake_up(tags=["kv_cache"])
'''
new2 = '''                if _SLEEP_ENABLED and "tags" in inspect.signature(self.inference_engine.wake_up).parameters:
                    self.inference_engine.wake_up(tags=["kv_cache"])
'''
assert old2 in s; s = s.replace(old2, new2, 1)
old3 = '''        else:
            self.inference_engine.sleep(level=1)

        self.module.train()'''
new3 = '''        elif _SLEEP_ENABLED:
            self.inference_engine.sleep(level=1)

        self.module.train()'''
assert old3 in s; s = s.replace(old3, new3, 1)
s = s.replace("from .base import BaseShardingManager\n", 'from .base import BaseShardingManager\n\n_SLEEP_ENABLED = os.environ.get("VERL_VLLM_SLEEP", "1") == "1"\n', 1)
assert "_SLEEP_ENABLED = " in s
open(p, "w").write(s)
# 3) main_ppo: pass selected env vars to ray workers
p = "/root/work/polyepo/verl/trainer/main_ppo.py"
s = open(p).read()
old = '''                    "VLLM_ALLOW_RUNTIME_LORA_UPDATING": "true",
                } 
            },'''
new = '''                    "VLLM_ALLOW_RUNTIME_LORA_UPDATING": "true",
                    **{k: v for k, v in os.environ.items() if k.startswith(("JUDGE_", "VERL_", "VLLM_", "FLASH_ATTENTION", "HF_", "HUGGINGFACE", "RAY_EXPERIMENTAL", "TRITON"))},
                } 
            },'''
assert old in s; s = s.replace(old, new, 1)
open(p, "w").write(s)
print("verl patched (no-sleep + env passthrough)")
