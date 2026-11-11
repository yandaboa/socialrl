# Find tokens where trainer and sampler log-probs disagree most; print them with context.
import json, pickle, sys, torch
from transformers import AutoModelForCausalLM, AutoTokenizer
model_dir, path, out = sys.argv[1], sys.argv[2], sys.argv[3]
tok = AutoTokenizer.from_pretrained(model_dir)
model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=torch.bfloat16, attn_implementation="flash_attention_2").cuda().eval()
data = pickle.load(open(path, "rb"))
rows, all_d = [], []
for si, s in enumerate(data):
    ids = torch.tensor(s["prompt"] + s["resp"], device="cuda")[None]
    with torch.no_grad():
        logp = torch.log_softmax(model(ids).logits[0, len(s["prompt"]) - 1 : -1].float(), -1)
    r = torch.tensor(s["resp"], device="cuda")
    lt = logp.gather(1, r[:, None])[:, 0].cpu()
    ls = torch.tensor(s["lp"])
    d = lt - ls
    all_d.append(d)
    for t in torch.nonzero(d.abs() > 0.7)[:, 0].tolist():
        top_s = sorted(s["top"][t].items(), key=lambda kv: -kv[1])[:4]
        top_t = torch.topk(logp[t], 4)
        rows.append(dict(sample=si, pos=t, len=len(s["resp"]), d=float(d[t]), lp_sampler=float(ls[t]), lp_train=float(lt[t]),
                         token=tok.decode([s["resp"][t]]),
                         before=tok.decode(s["resp"][max(0, t - 40):t]), after=tok.decode(s["resp"][t + 1:t + 12]),
                         sampler_top=[(tok.decode([k]), round(v, 3)) for k, v in top_s],
                         train_top=[(tok.decode([int(k)]), round(float(v), 3)) for v, k in zip(top_t.values, top_t.indices)]))
d = torch.cat(all_d)
w = d.exp()
summary = dict(tokens=d.numel(), frac_absd_gt_0_7=float((d.abs() > 0.7).float().mean()), frac_absd_gt_1=float((d.abs() > 1).float().mean()),
               frac_w_gt_2=float((w > 2).float().mean()), frac_w_lt_half=float((w < 0.5).float().mean()),
               mean_w=float(w.mean()), E_w_minus_1_sq=float(((w - 1) ** 2).mean()))
rows.sort(key=lambda r: -abs(r["d"]))
json.dump(dict(summary=summary, spikes=rows), open(out, "w"), indent=1, ensure_ascii=False)
print(summary)
