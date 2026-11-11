# e2e: patched verl apply_monkey_patch + tiny Qwen3 (flash_attention_2), packed rmpad input, fwd+bwd
import os, sys, torch
sys.path.insert(0, "/root/work/aiter_build/verl_aiter_fa/verify")
from transformers import Qwen3Config, Qwen3ForCausalLM
from verl.models.transformers.monkey_patch import apply_monkey_patch
import verl.models.transformers.monkey_patch as mp
print("verl from", mp.__file__)
cfg = Qwen3Config(vocab_size=1000, hidden_size=512, intermediate_size=1024, num_hidden_layers=2, num_attention_heads=8,
                  num_key_value_heads=2, head_dim=128, attn_implementation="flash_attention_2", torch_dtype=torch.bfloat16)
torch.manual_seed(0)
model = Qwen3ForCausalLM(cfg).to("cuda", torch.bfloat16)
apply_monkey_patch(model, ulysses_sp_size=1, use_remove_padding=True)
lens = [300, 17, 1200, 5]
ids = torch.randint(0, 1000, (1, sum(lens)), device="cuda")
pos = torch.cat([torch.arange(l) for l in lens]).view(1, -1).cuda()
def step():
    model.zero_grad()
    logits = model(input_ids=ids, position_ids=pos, use_cache=False).logits.float()
    logits.logsumexp(-1).mean().backward()
    return logits.detach(), torch.cat([p.grad.float().flatten() for p in model.parameters() if p.grad is not None])
l0, g0 = step()
import transformers.modeling_flash_attention_utils as mfu
print("before:", mfu._flash_varlen_fn.__module__, mfu._flash_varlen_fn.__name__)
os.environ["VERL_AITER_FA"] = "1"
apply_monkey_patch(model, ulysses_sp_size=1, use_remove_padding=True)
print("after:", mfu._flash_varlen_fn.__name__)
l1, g1 = step()
rel = lambda a, b: ((a - b).norm() / b.norm()).item()
print(f"logits rel {rel(l1, l0):.2e}  grads rel {rel(g1, g0):.2e}")
