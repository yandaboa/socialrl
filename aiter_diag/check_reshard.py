import torch
d = "/root/work/ckpt/polyepo_qwen3_4b"
def flat(step, ws, key):
    shards = [torch.load(f"{d}/global_step_{step}/actor/optim_world_size_{ws}_rank_{r}.pt", weights_only=False, map_location="cpu")["state"] for r in range(ws)]
    return {i: torch.cat([s[i][key] for s in shards]) for i in shards[0]}
a = flat(525, 2, "exp_avg_sq")   # last 2-GPU checkpoint (input of the reshard)
b = flat(850, 4, "exp_avg_sq")   # final 4-GPU checkpoint
c = b
tot_mis = tot_pad_a = tot_pad_b = tot_junk = 0
for i in a:
    n = min(a[i].numel(), b[i].numel())
    za, zb = a[i][:n] == 0, b[i][:n] == 0
    tot_pad_a += int(za.sum()); tot_pad_b += int(zb.sum())
    tot_mis += int((za != zb).sum())
    # positions that were padding in the 2-GPU layout must still be exactly zero after reshard + 25 steps
    tot_junk += int((c[i][:n][za] != 0).sum())
print(f"flat params: {len(a)}; zero slots in 2-GPU@525: {tot_pad_a}; zero slots in 4-GPU@850: {tot_pad_b}; mismatched zero positions: {tot_mis}; nonzero exp_avg at old pad slots: {tot_junk}")
def corr(x, y):
    x = x - x.mean(); y = y - y.mean()
    return float((x * y).sum() / (x.norm() * y.norm()))
g = torch.Generator().manual_seed(0)
rows = []
for i in a:
    n = min(a[i].numel(), b[i].numel())
    idx = torch.randint(0, n - 64, (200000,), generator=g)
    la, lb = torch.log(a[i][:n].double() + 1e-30), torch.log(b[i][:n].double() + 1e-30)
    rows.append((i, a[i].numel(), b[i].numel(), corr(la[idx], lb[idx]), corr(la[idx], lb[idx + 1]), corr(la[idx], lb[idx + 37])))
for r in rows[:3] + rows[-2:]:
    print("flat %d: numel 2gpu %d 4gpu %d | corr aligned %.3f, shifted+1 %.3f, shifted+37 %.3f" % r)
print("all flat params: min aligned corr %.3f, max shifted+37 corr %.3f" % (min(r[3] for r in rows), max(r[5] for r in rows)))
