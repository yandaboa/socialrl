"""Policy-update worker of the TPU loop: one process per chip under torchrun, alive for the whole run.

  torchrun --nproc_per_node=8 trainer.py --model START_CKPT --io RUN/io --weights DIR --ckpt RUN/ckpt [--resume RUN/ckpt/resume_step_N --start-step N]

loop.py hands it one file per step and waits for the answer:
  io/batch_<step>.pt   {"items": [{"ids", "mask", "adv", "mini"}], "n_mini", "save": bool}     written by the loop
  io/done_<step>.json  statistics and timings of the update                                     written by rank 0
  io/stop              ends the workers
After every step rank 0 writes the new weights in bfloat16 to --weights (default /dev/shm/<run>_weights: the servers reload them
from there); with "save" it also copies them to --ckpt/step_<step> and writes --ckpt/resume_step_<step> (float32 weights and
optimizer state; pass it as --resume with --start-step <step>).
The update itself is tcore.py: float32 weights sharded over the chips, PPO loss as in verl_s3/run_verl_s3.sh, lr 1e-6 AdamW."""
import os
if os.environ.get("TPU_PIN") == "1" and "LOCAL_RANK" in os.environ:      # before torch is imported: this rank's own chip (see tcore.init_dist)
    _c = os.environ.get("TPU_VISIBLE_DEVICES", "").split(",")
    if len(_c) > 1:
        os.environ["TPU_VISIBLE_DEVICES"] = os.environ["TPU_VISIBLE_CHIPS"] = _c[int(os.environ["LOCAL_RANK"])]
import argparse, json, os, shutil, sys, time
import torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tcore as T

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--io", required=True); ap.add_argument("--weights", required=True); ap.add_argument("--ckpt", required=True)
ap.add_argument("--resume", default=""); ap.add_argument("--start-step", type=int, default=0)
ap.add_argument("--lr", type=float, default=1e-6); ap.add_argument("--resp-cap", type=int, default=8192)
ap.add_argument("--micro-tokens", type=int, default=8192, help="padded tokens per micro-batch and chip")
ap.add_argument("--len-step", type=int, default=1024, help="padded lengths are multiples of this (fewer shapes to compile)")
ap.add_argument("--buckets", default="", help="comma-separated padded lengths, instead of --len-step (e.g. 1024,2048,3072,4096,6144,9216)")
ap.add_argument("--compile", type=int, default=0, help="1: run the model through torch.compile (TorchTPU); needs --static 1")
ap.add_argument("--static", type=int, default=int(T.PLAT == "tpu")); ap.add_argument("--pad-id", type=int, default=0)
ap.add_argument("--behaviour", type=int, default=1, help="1: keep the weights from before the last update (float32, on the device) and compute the old log-probs of a batch "
                "that was generated one update behind (loop.py --schedule lag1) with them, so the PPO ratio is taken against the policy that sampled the data. "
                "0: always the current weights. Not available with --shard host")
ap.add_argument("--shard", default="fsdp2", choices=["fsdp2", "host", "none", "dp"], help="fsdp2: float32 weights and optimizer sharded over the chips; "
                "dp: a whole float32 model and optimizer on every GPU (about 85 GB + activations), gradients summed once per gradient step; "
                "host: bfloat16 model on every chip, float32 weights and optimizer in host memory (no collectives on the accelerator)")
a = ap.parse_args()
rank, world, dev = T.init_dist(host=a.shard == "host")
say = lambda *x: print(f"[trainer {rank}/{world}]", *x, flush=True)
src = a.resume or a.model
HOST = a.shard == "host"
DP = a.shard == "dp"
pol = T.load_policy(src, dev, world, shard="none" if DP else a.shard, mesh=None if HOST else T.make_mesh(world))
if HOST:
    stepper = T.HostStepper(pol, rank, world, os.path.basename(os.path.normpath(a.weights)), a.lr); opt = stepper.opt
    named = stepper.named_master(pol) if rank == 0 else []          # rank 0 holds the float32 weights and the optimizer
else:
    opt = torch.optim.AdamW(pol.parameters(), lr=a.lr, betas=(0.9, 0.999), weight_decay=0.01, eps=1e-8)
    stepper = T.LocalStepper(pol, opt, world, replicas=DP); named = None
if a.resume and os.path.exists(os.path.join(a.resume, "opt.safetensors")) and (rank == 0 or not HOST):
    T.load_opt(opt, pol, rank, 1 if HOST else world, os.path.join(a.resume, "opt.safetensors"), named=named)
amp, scale = a.shard in ("none", "dp"), (world if a.shard == "fsdp2" else 1.0)
LSTEP = sorted(int(x) for x in a.buckets.split(",")) if a.buckets else a.len_step
if a.compile:
    T.use_compiled(pol)
say(f"ready: {src}, shard={a.shard}, peak {T.mem_gb(dev)} GiB")


def write_weights(step):
    t0 = time.time(); tmp = a.weights + ".tmp"
    if rank == 0:
        shutil.rmtree(tmp, ignore_errors=True)
    n = T.export_weights(pol, rank, tmp, named=named, writers=world if DP else 1)
    if rank == 0:
        shutil.rmtree(a.weights, ignore_errors=True); os.rename(tmp, a.weights)
        json.dump({"step": step, "tensors": n}, open(os.path.join(a.weights, "STEP.json"), "w"))
    return time.time() - t0


def save_ckpt(step, weights=True):
    """ckpt/step_N: the bfloat16 weights just written, with the config (8 GB for the 4B model; evaluation, analysis).
    ckpt/resume_step_N: float32 weights + optimizer state for --resume (50 GB for the 4B model); only the newest one is kept."""
    t0 = time.time(); d, r = os.path.join(a.ckpt, f"step_{step}"), os.path.join(a.ckpt, f"resume_step_{step}")
    T.export_weights(pol, rank, r + ".tmp", dtype=torch.float32, named=named)
    T.save_opt(opt, pol, rank, os.path.join(r + ".tmp", "opt.safetensors") if rank == 0 else "", named=named)
    if rank == 0:
        if weights:
            shutil.rmtree(d, ignore_errors=True); shutil.copytree(a.weights, d)
        for out in ((d, r + ".tmp") if weights else (r + ".tmp",)):
            for f in os.listdir(a.model):            # config (and tokenizer files, when the model has them) make the directory loadable on its own
                if not f.endswith((".safetensors", ".safetensors.index.json", ".md")) and f != "LICENSE" and os.path.isfile(os.path.join(a.model, f)):
                    shutil.copy(os.path.join(a.model, f), out)
        shutil.rmtree(r, ignore_errors=True); os.rename(r + ".tmp", r)
        for old in os.listdir(a.ckpt):
            if old.startswith("resume_step_") and old != f"resume_step_{step}":
                shutil.rmtree(os.path.join(a.ckpt, old), ignore_errors=True)
    return time.time() - t0


BG = {"t": None, "err": None}


def save_ckpt_bg(step, weights=True):
    """dp, rank 0 only: the state is copied to host memory (seconds), a thread writes the files while the next step trains"""
    import threading
    t0 = time.time(); d, r = os.path.join(a.ckpt, f"step_{step}"), os.path.join(a.ckpt, f"resume_step_{step}")
    join_bg()
    from concurrent.futures import ThreadPoolExecutor
    P = dict(pol.named_parameters()); S = {n: opt.state[p] for n, p in P.items() if opt.state.get(p)}
    jobs = [("w", n, p.detach()) for n, p in P.items()] + [("m." + n, n, s["exp_avg"]) for n, s in S.items()] + [("v." + n, n, s["exp_avg_sq"]) for n, s in S.items()]
    with ThreadPoolExecutor(16) as ex:          # 67 GB into fresh host memory: one thread needs half a minute for it
        got = list(ex.map(lambda j: j[2].cpu(), jobs))
    W = {n: t for (k, n, _), t in zip(jobs, got) if k == "w"}; O = {k: t for (k, n, _), t in zip(jobs, got) if k != "w"}
    O.update({"step." + n: torch.as_tensor(float(s["step"])).reshape(1) for n, s in S.items()})

    def work():
        try:
            from safetensors.torch import save_file
            T.export_weights(pol, 0, r + ".tmp", dtype=torch.float32, named=list(W.items())); save_file(O, os.path.join(r + ".tmp", "opt.safetensors"))
            if weights:
                T.export_weights(pol, 0, d + ".tmp", named=list(W.items())); json.dump({"step": step}, open(os.path.join(d + ".tmp", "STEP.json"), "w"))
            for out in ((d + ".tmp", r + ".tmp") if weights else (r + ".tmp",)):
                for f in os.listdir(a.model):
                    if not f.endswith((".safetensors", ".safetensors.index.json", ".md")) and f not in ("LICENSE", "STEP.json") and os.path.isfile(os.path.join(a.model, f)):
                        shutil.copy(os.path.join(a.model, f), out)
            for x in ((d, r) if weights else (r,)):
                shutil.rmtree(x, ignore_errors=True); os.rename(x + ".tmp", x)
            for old in os.listdir(a.ckpt):
                if old.startswith("resume_step_") and old != f"resume_step_{step}":
                    shutil.rmtree(os.path.join(a.ckpt, old), ignore_errors=True)
            say(f"checkpoint of step {step} written, {time.time() - t0:.0f} s after its start")
        except Exception as e:
            BG["err"] = e
    BG["t"] = threading.Thread(target=work); BG["t"].start()
    return time.time() - t0


def join_bg():
    if BG["t"] is not None:
        BG["t"].join(); BG["t"] = None
    if BG["err"] is not None:
        raise RuntimeError(f"writing a checkpoint failed: {BG['err']!r}")


PS = [p for p in pol.parameters()]
prev, prev_ver = None, None          # the weights before the last update and their version (number of updates in them)


def swap_prev():
    """exchange the model's weights with the snapshot, in place"""
    with torch.no_grad():
        for p, q in zip(PS, prev):
            tmp = p.detach().clone(); p.copy_(q); q.copy_(tmp); del tmp


if a.start_step == 0 or a.resume:
    write_weights(a.start_step)          # the servers load exactly what the trainer holds, also after a resume
if rank == 0:
    json.dump({"ready": True, "world": world}, open(os.path.join(a.io, "trainer_ready.json"), "w"))
step = a.start_step
while True:
    while True:           # the next batch is the lowest-numbered one after the last step done (the loop may skip a step)
        nxt = sorted(s for s in (int(f[6:-3]) for f in os.listdir(a.io) if f.startswith("batch_") and f.endswith(".pt")) if s > step)
        if nxt:
            break
        if os.path.exists(os.path.join(a.io, "stop")):
            join_bg(); say("stop"); sys.exit(0)
        time.sleep(0.5)
    cur = step; step = nxt[0]            # cur: the version of the weights held now (the last step trained)
    b = torch.load(os.path.join(a.io, f"batch_{step}.pt"))
    items = b["items"]; T.assign(items, world)
    T.mem_gb(dev, reset=True); t = T.Timer(dev)
    # old log-probs under the policy that generated the batch: the current weights, or (one update behind) the snapshot
    ver = b.get("version", cur); beh = cur; SNAP = bool(a.behaviour) and not HOST
    if SNAP and ver != cur and prev is not None and ver == prev_ver:
        swap_prev(); beh = ver
    elif ver != cur and rank == 0:
        say(f"step {step}: batch generated by version {ver}, weights held: {cur}" + (f" and {prev_ver}" if prev is not None else "") + "; old log-probs from the current weights")
    T.old_logprobs(pol, items, rank, world, dev, a.micro_tokens, a.pad_id, step=LSTEP, static=bool(a.static), amp=amp)
    if SNAP:                             # afterwards the model holds the current weights again and the snapshot is a copy of them (= "before this update")
        with torch.no_grad():
            if beh != cur:
                for p, q in zip(PS, prev):
                    p.copy_(q)
            elif prev is None:
                prev = [p.detach().clone() for p in PS]
            else:
                for p, q in zip(PS, prev):
                    q.copy_(p)
        prev_ver = cur
    t_old = t.lap()
    st = T.update(pol, stepper, items, rank, world, dev, b["n_mini"], a.micro_tokens, a.resp_cap, a.pad_id, step=LSTEP, static=bool(a.static), amp=amp, grad_scale=scale); t_up = t.lap()
    t_w = write_weights(step)
    t_ck = 0.0
    if b.get("save") or b.get("resume"):      # "resume": only the resume state
        t_ck = (save_ckpt_bg(step, weights=bool(b.get("save"))) if rank == 0 else 0.0) if DP else save_ckpt(step, weights=bool(b.get("save")))
    if DP and world > 1 and (step - a.start_step) % 10 == 1:
        sp = stepper.spread()
        if rank == 0:
            say(f"step {step}: largest difference between the replicas' weight sums {sp:g}")
        assert sp == 0, f"the replicas have diverged: {sp}"
    if rank == 0:
        st.update(batch_version=ver, behaviour_version=beh, trained_version=cur)
        st.update(step=step, t_old=round(t_old, 1), t_update=round(t_up, 1), t_weights=round(t_w, 1), t_ckpt=round(t_ck, 1), mem_gib=T.mem_gb(dev), world=world)
        json.dump(st, open(os.path.join(a.io, f"done_{step}.json.tmp"), "w")); os.rename(os.path.join(a.io, f"done_{step}.json.tmp"), os.path.join(a.io, f"done_{step}.json"))
        say(f"step {step}: old-logprob {t_old:.1f}s update {t_up:.1f}s weights {t_w:.1f}s ckpt {t_ck:.1f}s kl {st['approx_kl']:.5f} (first gradient step {st['kl_by_mini_local'][0] if st['kl_by_mini_local'] else 0:.5f}, old log-probs from v{beh}, weights v{cur}) clip {st['clipfrac']:.4f} gnorm {st['grad_norm']:.3f} peak {st['mem_gib']} GiB")
