# Teacher-force sampled responses through the HF training model (bf16, flash-attn varlen path) and compare
# with the sampler's decode-time logprobs.  ATTN=triton (flash_attn ROCm Triton) or aiter (VERL_AITER_FA path).
import os, pickle, sys, torch
sys.path.insert(0, "/root/work/polyepo_fast")
from transformers import AutoModelForCausalLM
if os.environ.get("ATTN") == "aiter":
    os.environ["VERL_AITER_FA"] = "1"
    from verl.models.transformers.aiter_fa import maybe_patch_aiter_flash_attn
    maybe_patch_aiter_flash_attn()
model = AutoModelForCausalLM.from_pretrained(sys.argv[1], torch_dtype=torch.bfloat16, attn_implementation="flash_attention_2").cuda().eval()
out = {}
for path in sys.argv[2:]:
    data = pickle.load(open(path, "rb"))
    dl, k3, topkl, n, big = [], [], [], 0, 0
    for s in data:
        ids = torch.tensor(s["prompt"] + s["resp"], device="cuda")[None]
        with torch.no_grad():
            logits = model(ids).logits[0, len(s["prompt"]) - 1 : -1].float()
        logp = torch.log_softmax(logits, -1)
        r = torch.tensor(s["resp"], device="cuda")
        lp_train = logp.gather(1, r[:, None])[:, 0]
        lp_samp = torch.tensor(s["lp"], device="cuda")
        d = lp_train - lp_samp                     # log(pi_train / pi_sampler) on sampled tokens
        dl.append(d.abs()); k3.append(torch.exp(d) - 1 - d)
        for t, top in enumerate(s["top"]):         # KL(sampler || train) restricted to sampler's top-20
            toks = torch.tensor(list(top.keys()), device="cuda"); ps = torch.tensor(list(top.values()), device="cuda")
            topkl.append(float((ps.exp() * (ps - logp[t, toks])).sum()))
        big += int((d.abs() > 1.0).sum()); n += len(s["resp"])
    dl, k3 = torch.cat(dl), torch.cat(k3)
    out[path] = dict(tokens=n, mean_abs_dlogp=float(dl.mean()), p99_abs_dlogp=float(dl.quantile(0.99)) if n < 16_000_000 else None,
                     frac_abs_dlogp_gt1=big / n, kl_k3=float(k3.mean()), kl_top20=sum(topkl) / len(topkl))
    print(os.environ.get("ATTN"), os.path.basename(path), out[path], flush=True)
