"""Measure the trainer on the accelerator (run on the TPU VM; also runs with PLAT=cuda on a workstation).

  python probe_train.py --stage env
  python probe_train.py --stage single --model M [--lens 1024,4096,8192] [--shard bf16|none]     one chip: forward, forward + backward
  torchrun --nproc_per_node=8 probe_train.py --stage dist --model M [--n 64 --limit 8192]        sharded update over all chips
  python probe_train.py --stage parity --model M --ref ref.pt       log-probs of fixed text: writes ref.pt when missing (run it
                                                                    once with PLAT=cpu), else compares against it
Every result is printed as one line starting with RESULT."""
import os
if os.environ.get("TPU_PIN") == "1" and "LOCAL_RANK" in os.environ:      # before torch is imported: this rank's own chip (see tcore.init_dist)
    _c = os.environ.get("TPU_VISIBLE_DEVICES", "").split(",")
    if len(_c) > 1:
        os.environ["TPU_VISIBLE_DEVICES"] = os.environ["TPU_VISIBLE_CHIPS"] = _c[int(os.environ["LOCAL_RANK"])]
import argparse, json, os, random, sys, time, traceback
import torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tcore as T

ap = argparse.ArgumentParser()
ap.add_argument("--stage", required=True); ap.add_argument("--model"); ap.add_argument("--lens", default="1024,4096,8192")
ap.add_argument("--shard", default=""); ap.add_argument("--n", type=int, default=64); ap.add_argument("--limit", type=int, default=8192)
ap.add_argument("--static", type=int, default=1); ap.add_argument("--step", type=int, default=1024); ap.add_argument("--ref", default="")
ap.add_argument("--reps", type=int, default=3); ap.add_argument("--compile", type=int, default=0); ap.add_argument("--grad-ckpt", type=int, default=1)
a = ap.parse_args()
R = lambda **kw: print("RESULT " + json.dumps({"stage": a.stage, **kw}), flush=True)

if a.stage == "env":
    info = {"torch": torch.__version__, "plat": T.PLAT, "env": {k: v for k, v in os.environ.items() if k.startswith(("TPU", "TORCH_TPU", "WORLD", "PJRT", "XLA"))}}
    for name, fn in (("torch_tpu", lambda: __import__("torch_tpu").__version__), ("transformers", lambda: __import__("transformers").__version__),
                     ("accelerator", lambda: str(torch.accelerator.current_accelerator())), ("device_count", lambda: torch.accelerator.device_count()),
                     ("props", lambda: str(torch.tpu.get_device_properties())), ("mem_info", lambda: str(torch.accelerator.get_memory_info())),
                     ("cpus", lambda: os.cpu_count()), ("ram_gb", lambda: round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30))):
        try:
            info[name] = fn()
        except Exception as e:
            info[name] = f"ERR {e!r}"[:200]
    R(**info); sys.exit(0)

rank, world, dev = T.init_dist(host=a.shard == "host")
rng = random.Random(0)
if a.stage == "single":
    shard = a.shard or "bf16"
    t0 = time.time(); pol = T.load_policy(a.model, dev, 1, shard=shard, grad_ckpt=bool(a.grad_ckpt)); R(what="load", shard=shard, s=round(time.time() - t0, 1), mem=T.mem_gb(dev))
    amp = shard == "none"
    fn = torch.compile(pol, backend="tpu") if a.compile and T.PLAT == "tpu" else pol
    for spec in a.lens.split(","):          # "L" or "ROWSxL"
        rows, L = (int(x) for x in spec.split("x")) if "x" in spec else (1, int(spec))
        ids = torch.randint(1000, 200000, (rows, L)).to(dev); mask = torch.ones((rows, L)).to(dev)
        for mode in ("fwd", "fwd+bwd"):
            ts = []
            try:
                for _ in range(a.reps):
                    T.mem_gb(dev, reset=True); t = T.Timer(dev)
                    if mode == "fwd":
                        with torch.no_grad():
                            lp = T.run(fn, ids, mask, amp); s = float(lp.sum())
                    else:
                        pol.zero_grad(set_to_none=True); lp = T.run(fn, ids, mask, amp); (lp.sum() / L / rows).backward(); s = float(lp.detach().sum())
                    ts.append(round(t.lap(), 3))
                R(what=mode, rows=rows, L=L, shard=shard, compiled=a.compile, fuse=os.environ.get("TORCH_TPU_DEFER_AND_FUSE", "0"), times=ts, tok_s=round(rows * L / min(ts)), mem=T.mem_gb(dev), lp_mean=round(s / L / rows, 3))
            except Exception as e:
                R(what=mode, rows=rows, L=L, shard=shard, compiled=a.compile, error=repr(e)[:600]); traceback.print_exc()
elif a.stage == "dist":
    shard = a.shard or "fsdp2"
    t0 = time.time(); pol = T.load_policy(a.model, dev, world, shard=shard, mesh=None if shard == "host" else T.make_mesh(world), grad_ckpt=bool(a.grad_ckpt))
    R(what="load", rank=rank, world=world, shard=shard, s=round(time.time() - t0, 1), mem=T.mem_gb(dev))
    items = []
    for i in range(a.n):      # lengths like a math rollout: prompt ~600, response 1.5k to 9k tokens
        n = rng.choice([int(x) for x in a.lens.split(",")] if a.lens != "1024,4096,8192" else [2000, 3000, 4500, 6000, 7500, 9000]); p = min(600, n // 2)
        items.append({"ids": [rng.randrange(1000, 200000) for _ in range(n)], "mask": [0] * p + [1] * (n - p), "adv": rng.uniform(-0.3, 0.3), "mini": i % 2})
    T.assign(items, world)
    if shard == "host":
        stepper = T.HostStepper(pol, rank, world, "probe", 1e-6)
    else:
        stepper = T.LocalStepper(pol, torch.optim.AdamW(pol.parameters(), lr=1e-6, betas=(0.9, 0.999), weight_decay=0.01, eps=1e-8), world)
    amp = shard == "none"
    if a.compile:
        T.use_compiled(pol)
    for rep in range(a.reps):          # the first repetition includes compilation of every shape
        T.mem_gb(dev, reset=True); t = T.Timer(dev)
        n_old = T.old_logprobs(pol, items, rank, world, dev, a.limit, 0, step=a.step, static=bool(a.static), amp=amp); t_old = t.lap()
        st = T.update(pol, stepper, items, rank, world, dev, 2, a.limit, 8192, 0, step=a.step, static=bool(a.static), amp=amp, grad_scale=world if shard == "fsdp2" else 1.0); t_up = t.lap()
        tot = sum(len(x["ids"]) for x in items)
        R(what="step", rep=rep, rank=rank, world=world, shard=shard, tokens=tot, t_old=round(t_old, 1), t_update=round(t_up, 1), old_tok_s=round(tot / t_old), update_tok_s=round(tot / t_up),
          mem=T.mem_gb(dev), kl_first=st["kl_by_mini_local"][0], grad_norms=[round(x, 4) for x in st["grad_norms"]], rounds=len(T.rounds(items, world, a.limit, a.step, bool(a.static))))
elif a.stage == "parity":
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model)
    text = ("Let n be a positive integer. We want the number of ordered pairs (a, b) with a + b = n and gcd(a, b) = 1. Since gcd(a, n - a) = gcd(a, n), "
            "the count is the number of a in [1, n - 1] coprime to n, which is Euler's totient of n for n > 1. ") * 6
    ids = torch.tensor([tok(text, add_special_tokens=False).input_ids[:768]]); mask = torch.ones(ids.shape)
    pol = T.load_policy(a.model, dev, 1, shard=a.shard or ("none" if T.PLAT == "cpu" else "bf16"), grad_ckpt=False); pol.eval()
    with torch.no_grad():
        lp = pol(ids.to(dev), mask.to(dev)).float().cpu()[0]
    if not os.path.exists(a.ref):
        torch.save(lp, a.ref); R(what="wrote reference", tokens=ids.shape[1], lp_mean=round(float(lp.mean()), 4))
    else:
        ref = torch.load(a.ref); d = (lp - ref).abs(); pd = (lp.exp() - ref.exp()).abs()
        R(what="parity", tokens=ids.shape[1], lp_mean=round(float(lp.mean()), 4), ref_mean=round(float(ref.mean()), 4), max_abs_lp_diff=round(float(d.max()), 4),
          mean_abs_lp_diff=round(float(d.mean()), 5), mean_abs_prob_diff=round(float(pd.mean()), 5), corr=round(float(torch.corrcoef(torch.stack([lp, ref]))[0, 1]), 5))
elif a.stage == "parts":          # where do the time and the memory of a forward pass go: body vs output layer, chunk size, explicit sync
    pol = T.load_policy(a.model, dev, 1, shard="bf16", grad_ckpt=False); pol.eval(); lm = pol.lm
    for spec in a.lens.split(","):
        rows, L = (int(x) for x in spec.split("x")) if "x" in spec else (1, int(spec))
        ids = torch.randint(1000, 200000, (rows, L)).to(dev)
        with torch.no_grad():
            for rep in range(2):
                T.mem_gb(dev, reset=True); t = T.Timer(dev); h = lm.model(input_ids=ids).last_hidden_state; s = float(h.float().abs().mean()); tb = t.lap()
            R(what="body", rows=rows, L=L, s=round(tb, 3), tok_s=round(rows * L / tb), mem=T.mem_gb(dev))
            hf, tf = h.reshape(-1, h.shape[-1]), ids.reshape(-1)
            for chunk, do_sync, form in ((2048, 0, "logsoftmax"), (512, 0, "logsoftmax"), (512, 1, "logsoftmax"), (512, 1, "lse"), (2048, 1, "lse"), (512, 1, "lse_bf16")):
                try:
                    for rep in range(2):
                        T.mem_gb(dev, reset=True); t = T.Timer(dev); parts = []
                        for s0 in range(0, hf.shape[0], chunk):
                            lg = lm.lm_head(hf[s0:s0 + chunk])
                            if form == "logsoftmax":
                                lp = torch.log_softmax(lg.float(), dim=-1).gather(-1, tf[s0:s0 + chunk, None]).squeeze(-1)
                            elif form == "lse":
                                lp = lg.gather(-1, tf[s0:s0 + chunk, None]).squeeze(-1).float() - torch.logsumexp(lg.float(), dim=-1)
                            else:
                                lp = (lg.gather(-1, tf[s0:s0 + chunk, None]).squeeze(-1) - torch.logsumexp(lg, dim=-1)).float()
                            parts.append(lp); del lg
                            if do_sync:
                                T.sync(dev)
                        v = float(torch.cat(parts).mean()); th = t.lap()
                    R(what="head", rows=rows, L=L, chunk=chunk, sync=do_sync, form=form, s=round(th, 3), mem=T.mem_gb(dev), lp_mean=round(v, 3))
                except Exception as e:
                    R(what="head", rows=rows, L=L, chunk=chunk, sync=do_sync, form=form, error=repr(e)[:300])
            del h, hf
elif a.stage == "lpcheck":        # log-probs of a server-sampled completion (check_serve.py --sample), recomputed by the trainer's model
    smp = json.load(open(a.ref)); ids = smp["prompt"] + smp["tokens"]; n = len(smp["tokens"])
    pol = T.load_policy(a.model, dev, 1, shard=a.shard or "bf16", grad_ckpt=False); pol.eval()
    with torch.no_grad():
        lp = pol(torch.tensor([ids]).to(dev), torch.ones((1, len(ids))).to(dev)).float().cpu()[0][-n:]
    srv = torch.tensor(smp["lps"]); d = (lp - srv).abs()
    R(what="trainer vs server log-probs of the server's sampled tokens", tokens=n, server_mean=round(float(srv.mean()), 4), trainer_mean=round(float(lp.mean()), 4),
      mean_abs_diff=round(float(d.mean()), 4), max_abs_diff=round(float(d.max()), 3), share_within_0p05=round(float((d < 0.05).float().mean()), 3),
      mean_ratio=round(float((lp - srv).exp().mean()), 4))
elif a.stage == "xfer":           # how fast do gradients leave a chip and weights enter it (a host-side optimizer needs both every gradient step)
    pol = T.load_policy(a.model, dev, 1, shard="bf16", grad_ckpt=True); ps = [q for q in pol.parameters()]
    n_bytes = sum(q.numel() * q.element_size() for q in ps)
    ids = torch.randint(1000, 200000, (1, 1024)).to(dev); (pol(ids, torch.ones((1, 1024)).to(dev)).sum() / 1024).backward(); T.sync(dev)
    for rep in range(2):
        t = T.Timer(dev); host = [q.grad.to("cpu") for q in ps]; t_out = t.lap()
        with torch.no_grad():
            for q, h in zip(ps, host):
                q.copy_(h.to(dev))
        t_in = t.lap()
        R(what="device to host (gradients) and host to device (weights), bfloat16", gb=round(n_bytes / 2 ** 30, 2), to_host_s=round(t_out, 2), to_device_s=round(t_in, 2),
          to_host_gb_s=round(n_bytes / 2 ** 30 / t_out, 2), to_device_gb_s=round(n_bytes / 2 ** 30 / t_in, 2))
    import numpy as np
    w = [h.float() for h in host]; m = [torch.zeros_like(x) for x in w]; v = [torch.zeros_like(x) for x in w]; g = [h.float() for h in host]
    opt = torch.optim.AdamW([torch.nn.Parameter(x) for x in w], lr=1e-6, weight_decay=0.01)
    for q, gg in zip(opt.param_groups[0]["params"], g):
        q.grad = gg
    for rep in range(2):
        t0 = time.time(); opt.step(); R(what="AdamW step on the host CPU, float32, all parameters", s=round(time.time() - t0, 2), threads=torch.get_num_threads())
