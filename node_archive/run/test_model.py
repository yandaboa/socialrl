import time, torch
t=time.time()
import verl.trainer.main_ppo  # catches missing deps
from verl.trainer.ppo import core_algos, ray_trainer
print("verl imports ok", round(time.time()-t,1))
from transformers import AutoModelForCausalLM, AutoTokenizer
name="Qwen/Qwen3-1.7B-Base"
tok=AutoTokenizer.from_pretrained(name)
m=AutoModelForCausalLM.from_pretrained(name, torch_dtype=torch.bfloat16, attn_implementation="flash_attention_2").cuda()
print("attn impl:", m.config._attn_implementation)
ids=tok(["The integral of x^2 from 0 to 1 is"]*2, return_tensors="pt").to("cuda")
with torch.no_grad():
    out=m(**ids)
print("logits", out.logits.shape, out.logits.float().abs().mean().item())
g=m.generate(**ids, max_new_tokens=20, do_sample=False)
print(tok.decode(g[0]))
# verl remove-padding style forward: position_ids + flash varlen via input_ids unpadded
from flash_attn.bert_padding import unpad_input
loss=m(**ids, labels=ids["input_ids"]).loss
loss.backward()
print("backward ok loss", loss.item())
