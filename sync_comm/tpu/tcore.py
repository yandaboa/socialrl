"""Core of the policy update for the s^3 trainer, independent of the accelerator. Used by trainer.py and probe_train.py.

PLAT picks the backend:  tpu  = TorchTPU (device "tpu", torch.distributed backend "tpu_dist", one process per chip)
                         cuda = NVIDIA (nccl), for testing the same code on a workstation
                         cpu  = gloo, for tests without an accelerator
Run under torchrun with one process per chip. The model is the text-only Qwen3.5 (AutoModelForCausalLM: no vision tower, no
MTP head), kept in float32 and sharded over the chips with FSDP2 (`fully_shard`); the forward and backward passes run in
bfloat16 and gradients are reduced in float32. A v6e chip has 32 GB: float32 weights + gradients + Adam for 4.2B parameters are
67 GB, so the update needs the sharding whatever the speed (8 chips: 8.4 GB per chip).

The loss is verl's PPO loss as configured in verl_s3/run_verl_s3.sh (and async_rl/rl_train.py): clip 0.2 / 0.28, dual clip 3,
seq-mean-token-sum-norm over the response cap, on the generated tokens only.

shard="host" is the alternative without any collective on the accelerator: every chip holds the whole model in bfloat16 and only
computes gradients; the float32 weights and the optimizer live in host memory (rank 0), gradients and weights cross through
shared memory once per gradient step (HostStepper). The processes then only need barriers (gloo), so this also runs where the
accelerator's own distributed backend or FSDP does not, and each chip's graph is static (compilable).

Every rank must run the same number of forward and backward passes (the sharding gathers and reduces in each one), so the
work of a step is laid out in rounds of one micro-batch per rank (`plan_rounds`); a rank without data in a round runs a
one-row dummy whose loss is zero.
"""
import os, time
import torch
import torch.distributed as dist

PLAT = os.environ.get("PLAT", "tpu")
BACKEND = {"tpu": "tpu_dist", "cuda": "nccl", "cpu": "gloo"}[PLAT]
CLIP_LO, CLIP_HI, CLIP_C, GRAD_CLIP = 0.2, 0.28, 3.0, 0.3
BF16 = torch.bfloat16


def init_dist(host=False):
    """-> (rank, world, device). host=True (shard="host"): the processes only exchange barriers and statistics, over gloo, and on
    a TPU every rank opens its own chip (the LOCAL_RANK-th of TPU_VISIBLE_DEVICES)."""
    # A chip per rank: with TPU_PIN=1 trainer.py / probe_train.py give rank i the i-th chip of TPU_VISIBLE_DEVICES before torch is
    # imported (needed for host=True, where the TPU's own launcher is not used).
    if PLAT == "tpu":
        try:
            import torch_tpu  # noqa: F401  (registers the "tpu" device; normally autoloaded with torch)
        except Exception as e:
            print(f"import torch_tpu: {e!r}", flush=True)
    if "RANK" in os.environ:
        dist.init_process_group(backend="gloo" if host else BACKEND)
        rank, world = dist.get_rank(), dist.get_world_size()
    else:
        rank, world = 0, 1
    if PLAT == "tpu":
        dev = torch.device("tpu")
    elif PLAT == "cuda":
        dev = torch.device("cuda", int(os.environ.get("LOCAL_RANK", 0))); torch.cuda.set_device(dev)
    else:
        dev = torch.device("cpu")
    return rank, world, dev


def sync(dev):
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)
    elif dev.type != "cpu":
        try:
            torch.accelerator.synchronize()
        except Exception:
            pass


def mem_gb(dev, reset=False):
    """peak accelerator memory of this process in GiB (None when the backend does not report it)"""
    try:
        if dev.type == "cuda":
            v = torch.cuda.max_memory_allocated(dev)
            if reset:
                torch.cuda.reset_peak_memory_stats(dev)
        elif dev.type == "cpu":
            return None
        else:
            v = torch.accelerator.max_memory_allocated()
            if reset:
                torch.accelerator.reset_peak_memory_stats()
        return round(v / 2 ** 30, 2)
    except Exception:
        return None


def make_mesh(world):
    """device mesh for the sharding: the default one on CUDA / CPU, an explicit "tpu" mesh on TorchTPU"""
    if PLAT != "tpu" or world == 1:
        return None
    try:
        from torch.distributed.device_mesh import init_device_mesh
        return init_device_mesh("tpu", (world,))
    except Exception as e:
        print(f"init_device_mesh('tpu'): {e!r}", flush=True)
    try:
        return torch.tpu.distributed.topology_aware_mesh((world,))
    except Exception as e:
        print(f"topology_aware_mesh: {e!r}", flush=True)
    return None


class Policy(torch.nn.Module):
    """Wraps the causal LM so that one forward call returns the per-token log-probs of the next tokens without ever keeping the
    full-vocabulary logits: positions go through the output layer in chunks, and with gradients a chunk is recomputed in
    backward (10k positions x 248k tokens in float32 would be 10 GB). It is also the root module that gets sharded, so the
    embedding / output matrix is gathered when this forward runs."""

    def __init__(self, lm, chunk=512, head_ckpt=True):
        super().__init__()
        self.lm, self.chunk, self.head_ckpt = lm, chunk, head_ckpt

    def _chunk_lp(self, hc, tc):
        lg = self.lm.lm_head(hc)
        return lg.gather(-1, tc[:, None]).squeeze(-1).float() - torch.logsumexp(lg.float(), dim=-1)

    def forward(self, ids, mask):
        """ids (b, L) long, mask (b, L) float: 1 on generated tokens. -> (b, L-1) log-prob of ids[:, 1:], zero where mask is 0.
        Right padding only and the model is causal, so padding does not change the real positions."""
        from torch.utils.checkpoint import checkpoint
        h = self.lm.model(input_ids=ids).last_hidden_state
        B, L, D = h.shape
        hf, tf = h[:, :-1].reshape(-1, D), ids[:, 1:].reshape(-1)
        parts = []
        for s in range(0, hf.shape[0], self.chunk):
            if self.head_ckpt and torch.is_grad_enabled() and hf.requires_grad:
                parts.append(checkpoint(self._chunk_lp, hf[s:s + self.chunk], tf[s:s + self.chunk], use_reentrant=False))
            else:
                parts.append(self._chunk_lp(hf[s:s + self.chunk], tf[s:s + self.chunk]))
                if h.device.type == "tpu" and not torch.is_grad_enabled() and not torch.compiler.is_compiling():
                    sync(h.device)        # eager TorchTPU frees a chunk's logits only once the chunk has run (measured: 17.6 -> 9.3 GiB at 4096 tokens)
        return torch.cat(parts).view(B, L - 1).float() * mask[:, 1:]


def load_policy(path, dev, world, shard="fsdp2", grad_ckpt=True, chunk=512, mesh=None):
    """Text-only model on `dev`; shard = fsdp2 (float32 shards, bfloat16 compute) | host (bfloat16 on the chip, float32 copy in
    pol.master for HostStepper) | none (float32 weights, bfloat16 autocast: one device holds everything) | bf16 (weights
    themselves in bfloat16, forward/backward only: speed probes)."""
    from transformers import AutoModelForCausalLM
    lm = AutoModelForCausalLM.from_pretrained(path, dtype=BF16 if shard == "bf16" else torch.float32)
    lm.config.use_cache = False
    if grad_ckpt:
        lm.gradient_checkpointing_enable()
        for layer in list(lm.model.layers)[:int(os.environ.get("TRAIN_NOCKPT_LAYERS", "0"))]:       # these keep their activations (more memory, no second forward pass)
            layer.gradient_checkpointing = False
    master = None
    if shard == "host":            # float32 copy for the host (the caller keeps it on rank 0), bfloat16 model on the chip
        master = [p.detach().clone() for p in lm.parameters()]
        lm = lm.to(BF16)
    pol = Policy(lm, int(os.environ.get("TRAIN_CHUNK", chunk)), head_ckpt=grad_ckpt).to(dev)      # TRAIN_CHUNK=4096 on a large GPU: 5% faster than 512 (MI355X)
    pol.train()
    if PLAT == "tpu" and os.environ.get("TPU_LAYER_SYNC", "1") == "1":
        # eager TorchTPU frees temporaries only once the queued work has run (measured on the output layer): run it at every layer boundary
        def _sync_hook(mod, args, out):
            if not torch.compiler.is_compiling():
                sync(dev)
        for layer in lm.model.layers:
            layer.register_forward_hook(_sync_hook)
    if master is not None:
        object.__setattr__(pol, "master", master)
    if shard == "fsdp2":
        from torch.distributed.fsdp import fully_shard, MixedPrecisionPolicy
        mp = MixedPrecisionPolicy(param_dtype=BF16, reduce_dtype=torch.float32)
        kw = {"mp_policy": mp, **({"mesh": mesh} if mesh is not None else {})}
        for layer in lm.model.layers:
            fully_shard(layer, **kw)
        fully_shard(pol, **kw)
    return pol


def local(t):
    """this rank's piece of a sharded tensor (the tensor itself when it is not sharded)"""
    return t.to_local() if hasattr(t, "to_local") else t


def full(t):
    """the whole tensor of a sharded one (a collective: every rank must call it at the same point)"""
    return t.full_tensor() if hasattr(t, "full_tensor") else t


def clip_grad(params, world, max_norm=GRAD_CLIP):
    """global gradient-norm clipping over all ranks' shards -> the norm before clipping"""
    sq = None
    for p in params:
        if p.grad is not None:
            g = local(p.grad).float()
            sq = (g * g).sum() if sq is None else sq + (g * g).sum()
    if world > 1 and any(hasattr(p, "to_local") or hasattr(p.grad, "to_local") for p in params if p.grad is not None):
        dist.all_reduce(sq, op=dist.ReduceOp.SUM)     # sharded: each rank holds a different piece
    norm = float(sq.sqrt())
    if norm > max_norm:
        for p in params:
            if p.grad is not None:
                p.grad.mul_(max_norm / (norm + 1e-6))
    return norm


def ppo_terms(lp, old, adv, m, resp_cap):
    """lp, old, m: (b, L-1); adv: (b, 1). -> (sum over the batch of the per-sequence loss, clipped tokens, sum of old - new, tokens)"""
    ratio = torch.exp(lp - old)
    pg = torch.maximum(-adv * ratio, -adv * torch.clamp(ratio, 1 - CLIP_LO, 1 + CLIP_HI))
    pg = torch.where(adv < 0, torch.minimum(pg, -adv * CLIP_C), pg)
    seq = (pg * m).sum(-1) / resp_cap                      # seq-mean-token-sum-norm
    with torch.no_grad():
        clipped = (((ratio - 1).abs() > CLIP_LO).float() * m).sum()
        kl = ((old - lp) * m).sum()
    return seq.sum(), clipped, kl, m.sum()


# ------------------------------------------------------------------ batching
def bucket_len(n, step):
    """padded length of an n-token sequence: the next multiple of `step`, or with a list of lengths the first one that fits
    (a compiled backend compiles once per padded shape, so a short list of lengths keeps the number of compilations small)"""
    if isinstance(step, int):
        return -(-n // step) * step
    return next((b for b in step if b >= n), -(-n // step[-1]) * step[-1])


def assign(items, world):
    """Give every item a rank (x["rank"]), balancing the tokens of each mini-batch (x["mini"]) over the ranks. Deterministic,
    so every rank computes the same assignment from the same batch file."""
    load = {}
    for i in sorted(range(len(items)), key=lambda i: (-len(items[i]["ids"]), i)):
        ld = load.setdefault(items[i].get("mini", 0), [0] * world)
        r = min(range(world), key=lambda r: (ld[r], r))
        items[i]["rank"] = r; ld[r] += len(items[i]["ids"])


def micro_batches(items, idx, limit, step=512, static=False):
    """Padded micro-batches of at most `limit` tokens over the items `idx` (always at least one sequence each), lengths rounded
    up to `step`. -> list of (item indices, padded length, rows). static=True gives every padded length one fixed number of
    rows (limit // length; the spare rows are empty), so that a compiled backend sees one shape per length."""
    out, cur, L = [], [], 0
    for i in sorted(idx, key=lambda i: (len(items[i]["ids"]), i)):
        Li = bucket_len(len(items[i]["ids"]), step)
        if cur and Li * (len(cur) + 1) > limit:
            out.append((cur, L)); cur = []
        cur.append(i); L = Li
    if cur:
        out.append((cur, L))
    return [(c, L, max(len(c), limit // L) if static else len(c)) for c, L in out]


def rounds(items, world, limit, step=512, static=False, mini=None):
    """-> rounds[k][rank] = (indices, L, rows): one micro-batch per rank per round, for the items of mini-batch `mini` (all
    items when None). A rank that has run out gets a dummy batch (no indices, one short empty row)."""
    per = [micro_batches(items, [i for i, x in enumerate(items) if x["rank"] == r and (mini is None or x.get("mini", 0) == mini)], limit, step, static)
           for r in range(world)]
    n = max(len(p) for p in per)
    return [[per[r][k] if k < len(per[r]) else ([], step if isinstance(step, int) else step[0], 1) for r in range(world)] for k in range(n)]


def pad(items, idx, L, rows, pad_id, dev, with_old=False):
    """-> ids (rows, L) long, mask (rows, L) float, adv (rows, 1), old (rows, L-1) or None"""
    ids = torch.full((rows, L), pad_id, dtype=torch.long)
    mask = torch.zeros((rows, L), dtype=torch.float32)
    adv = torch.zeros((rows, 1), dtype=torch.float32)
    old = torch.zeros((rows, L - 1), dtype=torch.float32) if with_old else None
    for r, i in enumerate(idx):
        x = items[i]; n = len(x["ids"])
        ids[r, :n] = torch.as_tensor(x["ids"]); mask[r, :n] = torch.as_tensor(x["mask"], dtype=torch.float32); adv[r, 0] = float(x.get("adv", 0.0))
        if with_old:
            old[r, :n - 1] = torch.as_tensor(x["old_lp"], dtype=torch.float32)
    return ids.to(dev), mask.to(dev), adv.to(dev), (old.to(dev) if with_old else None)


class Timer:
    def __init__(self, dev):
        self.dev, self.t = dev, time.time()

    def lap(self):
        sync(self.dev); t = time.time(); d, self.t = t - self.t, t
        return d


# ------------------------------------------------------------------ the two passes of a step
def use_compiled(pol):
    """route run() through torch.compile(pol, backend="tpu") (TorchTPU; one compilation per input shape, so use static batches)"""
    object.__setattr__(pol, "_fn", torch.compile(pol, backend="tpu") if PLAT == "tpu" else torch.compile(pol))


def run(pol, ids, mask, amp):
    pol = getattr(pol, "_fn", pol)
    if amp:      # unsharded float32 weights: bfloat16 autocast (the sharded model computes in bfloat16 by its own policy)
        with torch.autocast(device_type=ids.device.type, dtype=BF16):
            return pol(ids, mask)
    return pol(ids, mask)


def old_logprobs(pol, items, rank, world, dev, limit, pad_id, step=512, static=False, amp=False):
    """log-probs of every item's tokens under the current weights, before the update (x["old_lp"], on this rank's items)"""
    n_tok = 0
    with torch.no_grad():
        for rnd in rounds(items, world, limit, step, static):
            idx, L, rows = rnd[rank]
            ids, mask, _, _ = pad(items, idx, L, rows, pad_id, dev)
            lp = run(pol, ids, mask, amp).float().cpu()
            for r, i in enumerate(idx):
                items[i]["old_lp"] = lp[r, :len(items[i]["ids"]) - 1].clone(); n_tok += len(items[i]["ids"])
    return n_tok


class LocalStepper:
    """gradient step on the accelerator: global-norm clipping over all ranks' shards, then the optimizer (FSDP2, or one device).
    replicas=True (shard="dp"): every rank holds the whole model and has the gradient of its own sequences; the gradients are summed
    over the ranks once per gradient step, after which every rank takes the same optimizer step."""

    def __init__(self, pol, opt, world, replicas=False):
        self.params, self.opt, self.world, self.replicas = [p for p in pol.parameters() if p.requires_grad], opt, world, replicas

    def zero(self):
        self.opt.zero_grad(set_to_none=True)

    def step(self):
        if self.replicas and self.world > 1:
            for p in self.params:
                if p.grad is None:
                    p.grad = torch.zeros_like(p)
                dist.all_reduce(p.grad, op=dist.ReduceOp.SUM)
        norm = clip_grad(self.params, self.world); self.opt.step()
        return norm

    def spread(self):
        """replicas: largest difference between the ranks' weights (a per-tensor sum in float64); 0 when they are identical"""
        v = torch.stack([p.detach().double().sum() for p in self.params]); lo, hi = v.clone(), v.clone()
        dist.all_reduce(lo, op=dist.ReduceOp.MIN); dist.all_reduce(hi, op=dist.ReduceOp.MAX)
        return float((hi - lo).abs().max())


class HostStepper:
    """shard="host": after the backward passes every rank copies its bfloat16 gradients into a shared-memory buffer; rank 0 sums
    them in float32, clips, runs AdamW on the float32 master weights in host memory and publishes the new weights in bfloat16;
    every rank copies them back onto its chip. Gradients of the micro-batches accumulate on the chip in bfloat16."""

    def __init__(self, pol, rank, world, tag, lr, betas=(0.9, 0.999), weight_decay=0.01, eps=1e-8, max_norm=GRAD_CLIP):
        self.params, self.rank, self.world, self.max_norm = list(pol.parameters()), rank, world, max_norm
        self.sizes = [p.numel() for p in self.params]; self.total = sum(self.sizes); d = "/dev/shm"
        self.g = torch.from_file(f"{d}/{tag}_g{rank}", shared=True, size=self.total, dtype=BF16)
        self.master = self.opt = None
        if rank == 0:
            self.w = torch.from_file(f"{d}/{tag}_w", shared=True, size=self.total, dtype=BF16)
            self.master = [torch.nn.Parameter(m) for m in pol.master]
            self.opt = torch.optim.AdamW(self.master, lr=lr, betas=betas, weight_decay=weight_decay, eps=eps)
        object.__setattr__(pol, "master", None)
        if world > 1:
            dist.barrier()
        if rank == 0:
            self.gs = [self.g] + [torch.from_file(f"{d}/{tag}_g{r}", shared=True, size=self.total, dtype=BF16) for r in range(1, world)]
        else:
            self.w = torch.from_file(f"{d}/{tag}_w", shared=True, size=self.total, dtype=BF16)

    def named_master(self, pol):
        return [(n, m) for (n, _), m in zip(pol.named_parameters(), self.master)]

    def zero(self):
        for p in self.params:
            p.grad = None

    def bar(self):
        if self.world > 1:
            dist.barrier()

    def step(self):
        off = 0
        for p, n in zip(self.params, self.sizes):                    # chip -> host
            if p.grad is None:
                self.g[off:off + n].zero_()
            else:
                self.g[off:off + n].copy_(p.grad.reshape(-1))
            off += n
        self.bar()
        norm = 0.0
        if self.rank == 0:
            off, sq = 0, 0.0
            for m, n in zip(self.master, self.sizes):
                g = self.gs[0][off:off + n].float()
                for o in self.gs[1:]:
                    g += o[off:off + n]
                sq += float(torch.linalg.vector_norm(g)) ** 2; m.grad = g.view_as(m); off += n
            norm = sq ** 0.5
            if norm > self.max_norm:
                for m in self.master:
                    m.grad.mul_(self.max_norm / (norm + 1e-6))
            self.opt.step()
            off = 0
            for m, n in zip(self.master, self.sizes):
                self.w[off:off + n].copy_(m.detach().reshape(-1)); m.grad = None; off += n
        self.bar()
        off = 0
        with torch.no_grad():
            for p, n in zip(self.params, self.sizes):                # host -> chip
                p.copy_(self.w[off:off + n].view_as(p)); off += n
        self.zero()
        if self.world > 1:                                           # every rank reports the same norm
            t = torch.tensor([norm]); dist.all_reduce(t, op=dist.ReduceOp.SUM); norm = float(t)
        return norm


def update(pol, stepper, items, rank, world, dev, n_mini, limit, resp_cap, pad_id, step=512, static=False, amp=False, grad_scale=1.0):
    """One epoch: a gradient step per mini-batch (x["mini"] in 0..n_mini-1). Returns the step's statistics, summed over ranks."""
    tot = torch.zeros(5, dtype=torch.float64)       # loss x sequences, clipped tokens, sum(old - new), tokens, sequences
    norms, kls = [], []          # kls: this rank's sum(old - new) and tokens per mini-batch (the first must be ~0: same weights)
    skipped = [0, 0]             # sequences dropped for memory on this rank, and the largest such micro-batch in tokens
    for k in range(n_mini):
        n_seq = sum(1 for x in items if x.get("mini", 0) == k)
        if not n_seq:
            continue
        stepper.zero(); kls.append([0.0, 0.0])
        for rnd in rounds(items, world, limit, step, static, mini=k):
            idx, L, rows = rnd[rank]
            ids, mask, adv, old = pad(items, idx, L, rows, pad_id, dev, with_old=True)
            try:
                lp = run(pol, ids, mask, amp)
                s, clipped, kl, ntok = ppo_terms(lp, old, adv, mask[:, 1:], resp_cap)
                (s * (grad_scale / n_seq)).backward()
            except Exception as e:
                # host mode: ranks are independent, so a micro-batch that does not fit is dropped (and counted) instead of ending the run
                if not (isinstance(stepper, HostStepper) and "memory" in repr(e).lower()):
                    raise
                skipped[0] += len(idx); skipped[1] = max(skipped[1], L * rows)
                print(f"[rank {rank}] out of memory on a {rows} x {L} micro-batch: {len(idx)} sequences dropped from this step", flush=True)
                lp = s = None; sync(dev)
                continue
            tot += torch.tensor([float(s.detach()), float(clipped), float(kl), float(ntok), len(idx)], dtype=torch.float64)
            kls[-1][0] += float(kl); kls[-1][1] += float(ntok)
        norms.append(stepper.step())
    tot = torch.cat([tot, torch.tensor([float(skipped[0])], dtype=torch.float64)])
    if world > 1:
        t = tot.to(torch.float32); t = t if dist.get_backend() == "gloo" else t.to(dev)
        dist.all_reduce(t, op=dist.ReduceOp.SUM); tot = t.cpu().double()
    loss_sum, clipped, kl, ntok, nseq, nskip = tot.tolist()
    return {"skipped_for_memory": nskip, "loss": loss_sum / max(nseq, 1) * n_mini, "clipfrac": clipped / max(ntok, 1), "approx_kl": kl / max(ntok, 1), "tokens": ntok, "seqs": nseq,
            "grad_norm": sum(norms) / max(len(norms), 1), "grad_norms": norms, "kl_by_mini_local": [round(x / max(n, 1), 5) for x, n in kls]}


# ------------------------------------------------------------------ weights out, checkpoints
def export_weights(pol, rank, out_dir, dtype=BF16, prefix="model.language_model.", max_bytes=4e9, named=None, writers=1):
    """Write the text model's weights under the names of the original (multimodal) checkpoint: lm.model.X -> model.language_model.X
    (the output matrix is tied to the embedding and is not written), with the index file that lets transformers load the
    directory. Rank 0 writes; every rank must call this at the same point because gathering a sharded tensor is a collective.
    writers > 1 (replicas only, every rank holds everything): each rank writes its share of the tensors, rank 0 the index."""
    import json
    from safetensors.torch import save_file
    if rank == 0:
        os.makedirs(out_dir, exist_ok=True)
    cur, size, k, n, wmap = {}, 0, 0, 0, {}
    if writers > 1:
        dist.barrier(); load = [0] * writers; mine = set()          # after the barrier the directory exists
        for name, p in sorted(pol.named_parameters(), key=lambda x: (-x[1].numel(), x[0])):
            r = min(range(writers), key=lambda r: (load[r], r)); load[r] += p.numel()
            if r == rank:
                mine.add(name)
        named = [(m, p) for m, p in pol.named_parameters() if m in mine]

    def flush():
        nonlocal cur, size, k
        fn = f"model-{rank * 100 + k:05d}.safetensors"; save_file(cur, os.path.join(out_dir, fn), metadata={"format": "pt"})
        wmap.update({key: fn for key in cur}); cur, size, k = {}, 0, k + 1

    for name, p in (named if named is not None else pol.named_parameters()):      # named: (name, whole tensor) pairs held by this rank (host mode)
        t = full(p.detach())
        if rank != 0 and writers == 1:
            continue
        assert name.startswith("lm.model."), name
        t = t.to(dtype).cpu().contiguous(); cur[prefix + name[len("lm.model."):]] = t; size += t.numel() * t.element_size(); n += 1
        if size > max_bytes:
            flush()
    if cur:
        flush()
    if writers > 1:
        got = [None] * writers; dist.all_gather_object(got, (wmap, n)); wmap = {a: b for w, _ in got for a, b in w.items()}; n = sum(m for _, m in got)
    if rank == 0:
        json.dump({"metadata": {}, "weight_map": wmap}, open(os.path.join(out_dir, "model.safetensors.index.json"), "w"))
    return n


def save_opt(opt, pol, rank, path, named=None):
    """Adam moments of every parameter as whole float32 tensors in one file (rank 0 writes; a collective, like export_weights)."""
    from safetensors.torch import save_file
    out = {}
    for name, p in (named if named is not None else pol.named_parameters()):
        st = opt.state.get(p)
        if not st:
            continue
        m, v = full(st["exp_avg"]), full(st["exp_avg_sq"])
        if rank == 0:
            out["m." + name], out["v." + name] = m.float().cpu(), v.float().cpu()
            out["step." + name] = torch.as_tensor(float(st["step"])).reshape(1)
    if rank == 0:
        save_file(out, path)


def load_opt(opt, pol, rank, world, path, named=None):
    """Restore the Adam moments written by save_opt into this rank's shards (sharding along the first axis, in equal chunks)."""
    from safetensors import safe_open
    with safe_open(path, framework="pt", device="cpu") as f:
        for name, p in (named if named is not None else pol.named_parameters()):
            if "m." + name not in f.keys():
                continue
            st = {"step": torch.tensor(float(f.get_tensor("step." + name)[0]))}
            for key, fk in (("exp_avg", "m."), ("exp_avg_sq", "v.")):
                z = torch.zeros_like(p); loc = local(z); whole = f.get_tensor(fk + name)
                piece = whole if loc.shape == whole.shape else torch.chunk(whole, world, dim=0)[rank]
                assert piece.shape == loc.shape, (name, tuple(piece.shape), tuple(loc.shape))
                loc.copy_(piece.to(loc.dtype)); st[key] = z
            opt.state[p] = st
