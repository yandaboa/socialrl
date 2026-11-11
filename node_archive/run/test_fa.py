import torch, time
from flash_attn import flash_attn_func, flash_attn_varlen_func
from flash_attn.bert_padding import unpad_input, pad_input
torch.manual_seed(0)
b, s, h, d = 2, 1024, 16, 128
q = torch.randn(b, s, h, d, device="cuda", dtype=torch.bfloat16, requires_grad=True)
k = torch.randn(b, s, h, d, device="cuda", dtype=torch.bfloat16, requires_grad=True)
v = torch.randn(b, s, h, d, device="cuda", dtype=torch.bfloat16, requires_grad=True)
out = flash_attn_func(q, k, v, causal=True)
ref = torch.nn.functional.scaled_dot_product_attention(q.transpose(1,2), k.transpose(1,2), v.transpose(1,2), is_causal=True).transpose(1,2)
print("fwd max abs diff:", (out - ref).abs().max().item())
out.sum().backward()
print("bwd ok, grad norm:", q.grad.norm().item())
# varlen
cu = torch.tensor([0, 300, 1024+300], device="cuda", dtype=torch.int32)
qv = q.detach().reshape(-1, h, d)[:1324].clone().requires_grad_(True)
kv = k.detach().reshape(-1, h, d)[:1324].clone()
vv = v.detach().reshape(-1, h, d)[:1324].clone()
o = flash_attn_varlen_func(qv, kv, vv, cu, cu, 1024, 1024, causal=True)
o.sum().backward()
print("varlen ok", o.shape, torch.cuda.get_device_name(0))
