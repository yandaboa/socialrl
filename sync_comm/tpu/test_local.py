"""Check the sharded update against an unsharded reference on the same batch (workstation, small model).

  reference:  PLAT=cuda python test_local.py --model M --out ref.pt --shard none
  sharded:    PLAT=cuda python -m torch.distributed.run --nproc_per_node=2 test_local.py --model M --out fsdp.pt --shard fsdp2
  compare:    python test_local.py --compare ref.pt fsdp.pt
Both write the old log-probs, the statistics of the update and a sample of the weights after one step."""
import argparse, os, random, sys
import torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--model"); ap.add_argument("--out"); ap.add_argument("--shard", default="fsdp2"); ap.add_argument("--compare", nargs=2)
ap.add_argument("--n", type=int, default=24); ap.add_argument("--limit", type=int, default=4096); ap.add_argument("--lr", type=float, default=1e-5)
ap.add_argument("--grad-scale", type=float, default=1.0); ap.add_argument("--static", type=int, default=0)
a = ap.parse_args()
if a.compare:
    x, y = (torch.load(f) for f in a.compare)
    d = max(float((p - q).abs().max()) for p, q in zip(x["old"], y["old"]))
    print(f"old log-probs: max abs diff {d:.4f} (mean abs value {sum(float(p.abs().mean()) for p in x['old']) / len(x['old']):.3f})")
    for k in ("loss", "clipfrac", "approx_kl", "tokens", "seqs", "grad_norms"):
        print(f"{k}: {x['stats'][k]}  |  {y['stats'][k]}")
    for n in x["w"]:
        dx, dy = x["w"][n] - x["w0"][n], y["w"][n] - y["w0"][n]
        cos = float((dx * dy).sum() / (dx.norm() * dy.norm() + 1e-30))
        print(f"{n}: step size {float(dx.norm()):.3e} | {float(dy.norm()):.3e}, cosine of the two steps {cos:.4f}, start equal {bool((x['w0'][n] == y['w0'][n]).all())}")
    sys.exit(0)
import tcore as T
rank, world, dev = T.init_dist(host=a.shard == "host")
pol = T.load_policy(a.model, dev, world, shard=a.shard, chunk=512)
amp = a.shard == "none"
rng = random.Random(0); items = []
for i in range(a.n):
    n = rng.choice([180, 400, 700, 1100, 1500]); p = rng.randrange(40, 120)
    items.append({"ids": [rng.randrange(1000, 200000) for _ in range(n)], "mask": [0] * p + [int(rng.random() < 0.9) for _ in range(n - p)],
                  "adv": rng.uniform(-0.5, 0.5), "mini": i % 2})
T.assign(items, world)
names = ["lm.model.layers.0.mlp.gate_proj.weight", "lm.model.layers.11.mlp.down_proj.weight", "lm.model.norm.weight", "lm.model.embed_tokens.weight"]
named = dict(pol.named_parameters())
snap = lambda: {n: T.full(named[n]).detach().float().cpu().flatten()[:200000].clone() for n in names}
w0 = snap()
if a.shard == "host":
    stepper = T.HostStepper(pol, rank, world, "testlocal", a.lr)
    if rank == 0:         # compare the float32 master weights (the chip holds their bfloat16 rounding)
        named = dict(stepper.named_master(pol)); w0 = snap()
else:
    stepper = T.LocalStepper(pol, torch.optim.AdamW(pol.parameters(), lr=a.lr, betas=(0.9, 0.999), weight_decay=0.01, eps=1e-8), world)
T.mem_gb(dev, reset=True)
t = T.Timer(dev)
ntok = T.old_logprobs(pol, items, rank, world, dev, a.limit * 2, 0, static=bool(a.static), amp=amp); t_old = t.lap()
stats = T.update(pol, stepper, items, rank, world, dev, 2, a.limit, 8192, 0, static=bool(a.static), amp=amp, grad_scale=a.grad_scale); t_up = t.lap()
w = snap()
print(f"rank {rank}/{world} old-logprob {t_old:.1f}s ({ntok} tokens here) update {t_up:.1f}s peak {T.mem_gb(dev)} GiB stats {stats}", flush=True)
# old log-probs live on the rank that owns the item: collect them through files
torch.save({i: x["old_lp"] for i, x in enumerate(items) if x["rank"] == rank}, f"{a.out}.old{rank}")
if world > 1:
    torch.distributed.barrier()
if rank == 0:
    old = {}
    for r in range(world):
        old.update(torch.load(f"{a.out}.old{r}")); os.remove(f"{a.out}.old{r}")
    torch.save({"old": [old[i] for i in range(len(items))], "stats": stats, "w": w, "w0": w0}, a.out)
