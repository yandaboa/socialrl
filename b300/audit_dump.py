import pickle, glob, torch
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base")
rows = pickle.load(open(sorted(glob.glob("/root/work/board_dump/*.pkl"))[0], "rb"))
print(len(rows), "rows")
for k, r in enumerate(rows[:16]):
    P = len(r["prompt_ids"]); attn = torch.tensor(r["attn"]); lm = torch.tensor(r["loss_mask"])
    pa, ra = attn[:P], attn[P:]
    p_valid = int(pa.sum()); r_valid = int(ra.sum())
    ok_prompt = bool((pa[-p_valid:] == 1).all() and (pa[:P - p_valid] == 0).all())
    ok_resp = bool((ra[:r_valid] == 1).all() and (ra[r_valid:] == 0).all())
    ss = r["solution_start"]; lr = lm[P:]
    plan_len = int(lr[:ss].sum()); inj_len = ss - plan_len
    ok_mask = bool((lr[plan_len:ss] == 0).all() and (lr[ss:r_valid] == 1).all() and (lr[r_valid:] == 0).all() and lm[:P].sum() == 0)
    resp = r["response_ids"][:r_valid]
    inj = tok.decode(resp[plan_len:ss]); sol = tok.decode(resp[ss:ss + 40]); plan = tok.decode(resp[:plan_len])
    deg = "Assistant Assistant" in tok.decode(resp[ss:])
    print("[%d] prompt %d tok, plan %d, board %d, solution %d tok, finish=%s, layout ok=%s, degenerate=%s" % (k, p_valid, plan_len, inj_len, r_valid - ss, r["finish"], ok_prompt and ok_resp and ok_mask, deg))
    if k in (0, 9):
        print("   PROMPT TAIL:", repr(tok.decode(r["prompt_ids"][-p_valid:])[-160:]))
        print("   PLAN:", repr(plan[:200]))
        print("   INJ HEAD:", repr(inj[:120]), "... INJ TAIL:", repr(inj[-110:]))
        print("   SOLUTION HEAD:", repr(sol[:150]))
