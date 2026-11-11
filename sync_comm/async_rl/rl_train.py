"""Poly-EPO RL on teams of 8 asynchronously-messaging agents (Qwen3.5-4B), lean single-GPU trainer.

Per step: sample B prompts from Polaris -> one team of n agents per prompt (random agent ids in 1..128) rolled out against the
vLLM policy servers (rl_rollout.py) -> math_verify correctness + clustering judge -> Poly-EPO set advantages (4-subsets of the
n responses: set score = mean correctness x unique clusters / 4, advantage = set score - mean over sets, averaged per response)
-> PPO-clip update (clip 0.2/0.28, dual clip 3, loss agg seq-mean-token-sum-norm, lr 1e-6 AdamW, grad clip 0.3, 1 epoch,
mini-batches of B/2 prompts) on the generated tokens only (injected inbox/tool text is loss-masked) -> export bf16 weights ->
servers reload them.  Mirrors run_train_fast.sh / core_algos.compute_polyepo_advantage.

Usage (inside the vLLM image, see run_rl.sh): python rl_train.py --out /root/work/ckpt/async_rl --urls ... --judge-url ...
"""
import argparse, asyncio, collections, glob, itertools, json, math, os, random, shutil, sys, time
import numpy as np
import pandas as pd
import torch
from safetensors.torch import save as st_save


def save_file(tensors, path):  # safetensors' Rust file writer fails under proot (ENOENT); serialize in memory and write with Python
    with open(path, "wb") as f:
        f.write(st_save(tensors))
from transformers import AutoTokenizer, AutoModelForImageTextToText, AutoConfig
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rl_judge import correct, cluster_all
from gen_sync import SUFFIX, problem_text

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="Qwen/Qwen3.5-4B")
ap.add_argument("--served", default="policy")
ap.add_argument("--urls", required=True)
ap.add_argument("--judge-url", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--data", default="/root/work/polyepo/data/polaris/train.parquet")
ap.add_argument("--eval-prompts", default="/root/work/passk_eval/prompts.json")
ap.add_argument("--batch", type=int, default=64, help="prompts (= teams) per step")
ap.add_argument("--mini", type=int, default=32, help="prompts per optimizer step")
ap.add_argument("--n", type=int, default=8)
ap.add_argument("--gen-tokens", type=int, default=4096)
ap.add_argument("--resp-max", type=int, default=6144, help="max response tokens incl. injected text")
ap.add_argument("--micro-tokens", type=int, default=24576, help="padded tokens per micro-batch")
ap.add_argument("--lr", type=float, default=1e-6)
ap.add_argument("--steps", type=int, default=1000)
ap.add_argument("--eval-every", type=int, default=10)
ap.add_argument("--eval-n", type=int, default=100, help="MATH-500 problems per eval (1 team each)")
ap.add_argument("--save-every", type=int, default=10)
ap.add_argument("--teams-inflight", type=int, default=16)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--resume", default=None, help="checkpoint dir to resume from")
ap.add_argument("--no-reload", action="store_true", help="dry run: do not push weights to the servers")
ap.add_argument("--no-judge", action="store_true", help="dry run: all clusters distinct")
ap.add_argument("--no-eval", action="store_true")
ap.add_argument("--harness", choices=["async", "s3"], default="async", help="async = our protocol (rl_rollout.py); s3 = s^3 harness, coord_min arm (s3_rollout.py)")
ap.add_argument("--train-prompt", default=None, help="async: free|claim (default claim); s3: coord_min")
args = ap.parse_args()
if args.harness == "s3":
    from s3_rollout import S3Rollout as Rollout, EXTRAS
else:
    from rl_rollout import Rollout, EXTRAS
args.train_prompt = args.train_prompt or ("coord_min" if args.harness == "s3" else "claim")
EVAL_VARIANTS = tuple(EXTRAS)

CLIP_LO, CLIP_HI, CLIP_C, GRAD_CLIP = 0.2, 0.28, 3.0, 0.3
os.makedirs(args.out, exist_ok=True)
LOG = open(os.path.join(args.out, "metrics.jsonl"), "a")
random.seed(args.seed); torch.manual_seed(args.seed)
dev = torch.device("cuda:0")
torch.backends.cuda.preferred_blas_library("hipblas")  # hipBLASLt raises INTERNAL_ERROR on some shapes here and falls back slowly


def log(step, **kw):
    kw["step"], kw["time"] = step, time.time()
    LOG.write(json.dumps(kw) + "\n"); LOG.flush()
    print(f"[step {step}] " + " ".join(f"{k}={v:.4g}" if isinstance(v, float) else f"{k}={v}" for k, v in kw.items() if k not in ("step", "time")), flush=True)


# ------------------------------------------------------------------ data
tok = AutoTokenizer.from_pretrained(args.model)
rows = []
if args.data.endswith(".jsonl"):
    for l in open(args.data):
        x = json.loads(l)
        rows.append((x["problem"].strip(), str(x["answer"])))
df = pd.read_parquet(args.data) if args.data.endswith(".parquet") else pd.DataFrame([])
for r in df.itertuples():
    p = eval(r.prompt) if isinstance(r.prompt, str) else list(r.prompt)
    gt = eval(r.reward_model)["ground_truth"] if isinstance(r.reward_model, str) else r.reward_model["ground_truth"]
    txt = p[-1]["content"]
    if txt.endswith(SUFFIX):
        txt = txt[: txt.rfind("\n" + SUFFIX)] if "\n" + SUFFIX in txt else txt[: -len(SUFFIX)]
    txt = txt.replace("\\boxed{{}}", "\\boxed{}").strip()
    rows.append((txt, str(gt)))
print(f"{len(rows)} training prompts", flush=True)
ptok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Base")
ev = [r for r in json.load(open(args.eval_prompts)) if r["set"] == "math_500"][: args.eval_n]
eval_rows = [(problem_text(ptok, r["prompt_ids"]), str(r["gt"])) for r in ev]
order = list(range(len(rows))); random.shuffle(order)
pos = 0

# ------------------------------------------------------------------ model
cfg = AutoConfig.from_pretrained(args.model)
model = AutoModelForImageTextToText.from_pretrained(args.model, dtype=torch.float32, config=cfg)
model.gradient_checkpointing_enable()
model.config.use_cache = False
model.to(dev); model.train()
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=args.lr, betas=(0.9, 0.999), weight_decay=0.01, eps=1e-8)
start_step = 0
if args.resume:
    sd = torch.load(os.path.join(args.resume, "train_state.pt"), map_location="cpu")
    model.load_state_dict(sd["model"]); opt.load_state_dict(sd["opt"]); start_step = sd["step"]; pos = sd["pos"]; order = sd["order"]
    print("resumed from", args.resume, "step", start_step, flush=True)
idx_file = sorted(glob.glob(os.path.join(os.environ.get("HF_HOME", "/root/work/hf_cache"), "hub", "models--" + args.model.replace("/", "--"), "snapshots", "*", "model.safetensors.index.json")))[-1]
orig_keys = set(json.load(open(idx_file))["weight_map"].keys()) & set(model.state_dict().keys())  # drops the unused MTP head; lm_head is tied
print(f"{sum(p.numel() for p in params) / 1e9:.2f}B params; {len(orig_keys)} checkpoint tensors", flush=True)


def export_weights(step):
    d = os.path.join(args.out, "weights_tmp"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    sd = model.state_dict()
    out, shard, size, k = {}, 0, 0, 0
    for name in sorted(orig_keys):
        t = sd[name].detach().to(torch.bfloat16).cpu().contiguous()
        out[name] = t; size += t.numel() * 2
        if size > 4e9:
            save_file(out, os.path.join(d, f"model-{shard:05d}.safetensors")); out, shard, size = {}, shard + 1, 0
    if out:
        save_file(out, os.path.join(d, f"model-{shard:05d}.safetensors"))
    final = os.path.join(args.out, "weights_current"); shutil.rmtree(final, ignore_errors=True); os.rename(d, final)
    return final


def _chunk_lp(hc, tc):
    logits = model.lm_head(hc).float()
    return torch.log_softmax(logits, dim=-1).gather(-1, tc[:, None]).squeeze(-1)


def logprobs(ids, mask_resp, requires_grad):
    """ids: (b, L) long; per-token logprob of ids[:, 1:] where mask_resp[:, 1:] == 1 (else 0), shape (b, L-1).
    The full-vocab logits are never kept: positions are processed in chunks and the chunk is recomputed in backward."""
    from torch.utils.checkpoint import checkpoint
    ctx = torch.enable_grad() if requires_grad else torch.no_grad()
    with ctx, torch.autocast("cuda", dtype=torch.bfloat16):
        h = model.model(input_ids=ids).last_hidden_state  # (b, L, d); right padding only, causal => pads do not affect real tokens
        B, L, D = h.shape
        hf = h[:, :-1].reshape(-1, D)
        tf = ids[:, 1:].reshape(-1)
        mf = mask_resp[:, 1:].reshape(-1)
        CH = 4096
        parts = []
        for s in range(0, hf.shape[0], CH):
            if mf[s:s + CH].sum() == 0:
                parts.append(torch.zeros(min(CH, hf.shape[0] - s), device=dev, dtype=torch.float32))
                continue
            if requires_grad:
                parts.append(checkpoint(_chunk_lp, hf[s:s + CH], tf[s:s + CH], use_reentrant=False))
            else:
                parts.append(_chunk_lp(hf[s:s + CH], tf[s:s + CH]))
        lp = torch.cat(parts).view(B, L - 1)
    return lp.float() * mask_resp[:, 1:]


def micro_batches(items, limit):
    """items sorted by length; group into padded micro-batches of <= limit tokens"""
    items = sorted(items, key=lambda x: len(x["ids"]))
    cur, cur_max = [], 0
    for it in items:
        m = -(-max(cur_max, len(it["ids"])) // 512) * 512
        if cur and m * (len(cur) + 1) > limit:
            yield cur; cur, cur_max = [], 0; m = len(it["ids"])
        cur.append(it); cur_max = m
    if cur:
        yield cur


def pad(items):
    L = -(-max(len(x["ids"]) for x in items) // 512) * 512  # bucket lengths so Triton kernels are not recompiled per shape
    ids = torch.full((len(items), L), tok.pad_token_id, dtype=torch.long)
    mask = torch.zeros((len(items), L), dtype=torch.float32)
    for i, x in enumerate(items):
        ids[i, :len(x["ids"])] = torch.tensor(x["ids"]); mask[i, :len(x["mask"])] = torch.tensor(x["mask"], dtype=torch.float32)
    return ids.to(dev), mask.to(dev)


def polyepo_adv(scores, clusters, n_set=4):
    """scores, clusters: lists over the n responses of one prompt -> per-response advantage, per-response set-score mean, set stats"""
    n = len(scores)
    subsets = list(itertools.combinations(range(n), n_set))
    adv = np.zeros(n); ret = np.zeros(n); cnt = np.zeros(n)
    set_scores = []
    for s in subsets:
        div = len({clusters[i] for i in s if clusters[i] != 100}) / n_set
        set_scores.append(np.mean([scores[i] for i in s]) * div)
    set_scores = np.array(set_scores); base = set_scores.mean()
    for s, ss in zip(subsets, set_scores):
        for i in s:
            adv[i] += ss - base; ret[i] += ss; cnt[i] += 1
    return adv / cnt, ret / cnt, float(base)


# ------------------------------------------------------------------ loops
rollout = Rollout(tok, args.urls.split(","), args.served, gen_tokens=args.gen_tokens, resp_max=args.resp_max, teams_inflight=args.teams_inflight, seed=args.seed)


async def evaluate(step):
    for variant in EVAL_VARIANTS:
        t0 = time.time()
        teams = await rollout.run_batch([p for p, _ in eval_rows], n=args.n, seed=10_000 + step, user_extra=EXTRAS[variant])
        jobs = [(p + "\n" + SUFFIX, [a["text"] for a in tm]) for (p, _), tm in zip(eval_rows, teams)]
        cl = [list(range(1, args.n + 1)) for _ in jobs] if args.no_judge else await cluster_all(jobs, args.judge_url)
        accs, uniqs, sets, sends, pushes, stops, lens = [], [], [], [], [], [], []
        for (p, gt), tm, c in zip(eval_rows, teams, cl):
            sc = [correct(a["text"], gt) for a in tm]
            _, _, base = polyepo_adv(sc, c)
            accs.append(np.mean(sc)); uniqs.append(len({x for x in c if x != 100})); sets.append(base)
            sends.append(np.mean([a["n_send"] for a in tm])); pushes.append(np.mean([a["n_push"] for a in tm])); stops.append(np.mean([a["finish"] == "stop" for a in tm])); lens.append(np.mean([a["gen_tokens"] for a in tm]))
        v = variant
        log(step, **{f"eval_{v}_acc": float(np.mean(accs)), f"eval_{v}_clusters": float(np.mean(uniqs)), f"eval_{v}_setscore": float(np.mean(sets)), f"eval_{v}_pass8": float(np.mean([a > 0 for a in accs])),
                     f"eval_{v}_sends": float(np.mean(sends)), f"eval_{v}_pushes": float(np.mean(pushes)), f"eval_{v}_stop": float(np.mean(stops)), f"eval_{v}_len": float(np.mean(lens)), f"eval_{v}_time": time.time() - t0})
        json.dump([[{k: a[k] for k in ("agent_id", "text", "answer", "finish", "events", "transcript", "n_send", "n_recv", "n_push")} for a in tm] for tm in teams[:20]],
                  open(os.path.join(args.out, f"eval_{v}_samples_step{step}.json"), "w"))


async def train_step(step):
    global pos
    t0 = time.time()
    batch = []
    for _ in range(args.batch):
        if pos >= len(order):
            random.shuffle(order); pos = 0
        batch.append(rows[order[pos]]); pos += 1
    teams = await rollout.run_batch([p for p, _ in batch], n=args.n, seed=step, user_extra=EXTRAS[args.train_prompt])
    t_roll = time.time() - t0
    jobs = [(p + "\n" + SUFFIX, [a["text"] for a in tm]) for (p, _), tm in zip(batch, teams)]
    clusters = [list(range(1, args.n + 1)) for _ in jobs] if args.no_judge else await cluster_all(jobs, args.judge_url)
    t_judge = time.time() - t0 - t_roll
    items, stats = [], collections.defaultdict(list)
    for (p, gt), tm, cl in zip(batch, teams, clusters):
        sc = [correct(a["text"], gt) for a in tm]
        adv, ret, base = polyepo_adv(sc, cl)
        stats["acc"].append(np.mean(sc)); stats["clusters"].append(len({x for x in cl if x != 100})); stats["setscore"].append(base); stats["pass8"].append(float(any(sc)))
        stats["deg100"].append(np.mean([x == 100 for x in cl]))
        for a, ad, s, c in zip(tm, adv, sc, cl):
            stats["sends"].append(a["n_send"]); stats["recv"].append(a["n_recv"]); stats["pushes"].append(a["n_push"]); stats["waits"].append(a["n_wait"]); stats["bad_tool"].append(a["n_bad"])
            stats["stop"].append(a["finish"] == "stop"); stats["err"].append(a["finish"] == "error"); stats["gen_tokens"].append(a["gen_tokens"]); stats["resp_tokens"].append(len(a["ids"]) - a["prompt_len"])
            if a["finish"] != "error" and sum(a["mask"]) > 0:
                items.append({"ids": a["ids"], "mask": a["mask"], "adv": float(ad), "prompt": p})
    if step % args.save_every == 0 or step <= 2:
        json.dump([[{k: a[k] for k in ("agent_id", "text", "answer", "finish", "events", "transcript", "n_send", "n_recv", "n_push")} for a in tm] for tm in teams[:8]],
                  open(os.path.join(args.out, f"train_samples_step{step}.json"), "w"))
    # old log-probs
    t1 = time.time()
    model.eval()
    for mb in micro_batches(items, args.micro_tokens * 2):
        ids, mask = pad(mb)
        lp = logprobs(ids, mask, False)
        for i, x in enumerate(mb):
            x["old_lp"] = lp[i, :len(x["ids"]) - 1].cpu()
    model.train()
    t_oldlp = time.time() - t1
    # PPO update, mini-batches by prompt
    t2 = time.time()
    by_prompt = collections.defaultdict(list)
    for x in items:
        by_prompt[x["prompt"]].append(x)
    prompts = list(by_prompt); random.shuffle(prompts)
    n_mini = max(1, args.batch // args.mini)
    losses, clipfracs, kls, gnorms = [], [], [], []
    for mi in range(n_mini):
        mb_items = [x for p in prompts[mi::n_mini] for x in by_prompt[p]]
        if not mb_items:
            continue
        opt.zero_grad(set_to_none=True)
        for mb in micro_batches(mb_items, args.micro_tokens):
            ids, mask = pad(mb)
            lp = logprobs(ids, mask, True)
            m = mask[:, 1:]
            old = torch.zeros_like(lp)
            adv = torch.tensor([x["adv"] for x in mb], device=dev, dtype=torch.float32)[:, None]
            for i, x in enumerate(mb):
                old[i, :len(x["old_lp"])] = x["old_lp"].to(dev)
            ratio = torch.exp(lp - old)
            pg1 = -adv * ratio
            pg2 = -adv * torch.clamp(ratio, 1 - CLIP_LO, 1 + CLIP_HI)
            pg = torch.maximum(pg1, pg2)
            pg3 = -adv * CLIP_C
            pg = torch.where(adv < 0, torch.minimum(pg, pg3), pg)
            seq_loss = (pg * m).sum(-1) / args.resp_max            # seq-mean-token-sum-norm
            loss = seq_loss.sum() / len(mb_items)                    # mean over the mini-batch's sequences
            loss.backward()
            with torch.no_grad():
                losses.append(loss.item() * len(mb_items) / len(mb)); clipfracs.append((((ratio - 1).abs() > 0.2).float() * m).sum().item() / max(m.sum().item(), 1))
                kls.append(((old - lp) * m).sum().item() / max(m.sum().item(), 1))
        gn = torch.nn.utils.clip_grad_norm_(params, GRAD_CLIP)
        gnorms.append(float(gn))
        opt.step()
    t_train = time.time() - t2
    t3 = time.time()
    wdir = export_weights(step)
    if not args.no_reload:
        await rollout.reload_weights(wdir)
    t_sync = time.time() - t3
    log(step, **{k: float(np.mean(v)) for k, v in stats.items()}, n_seqs=len(items), loss=float(np.mean(losses)) if losses else 0.0, clipfrac=float(np.mean(clipfracs)) if clipfracs else 0.0,
        approx_kl=float(np.mean(kls)) if kls else 0.0, grad_norm=float(np.mean(gnorms)) if gnorms else 0.0, adv_abs=float(np.mean([abs(x["adv"]) for x in items])) if items else 0.0,
        t_rollout=t_roll, t_judge=t_judge, t_oldlp=t_oldlp, t_train=t_train, t_sync=t_sync, t_step=time.time() - t0)


def save_ckpt(step):
    d = os.path.join(args.out, f"step_{step}"); os.makedirs(d, exist_ok=True)
    torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "step": step, "pos": pos, "order": order}, os.path.join(d, "train_state.pt"))
    shutil.copytree(os.path.join(args.out, "weights_current"), os.path.join(d, "weights"), dirs_exist_ok=True)
    for old in sorted(glob.glob(os.path.join(args.out, "step_*")), key=lambda x: int(x.rsplit("_", 1)[1]))[:-2]:
        if int(old.rsplit("_", 1)[1]) % 50 != 0:
            shutil.rmtree(old, ignore_errors=True)


async def main():
    if args.resume and not args.no_reload:
        await rollout.reload_weights(export_weights(start_step))
        print("servers reloaded with resumed weights", flush=True)
    if start_step == 0 and not args.no_eval:
        await evaluate(0)
    for step in range(start_step + 1, args.steps + 1):
        await train_step(step)
        if step % args.eval_every == 0 and not args.no_eval:
            await evaluate(step)
        if step % args.save_every == 0:
            save_ckpt(step)


asyncio.run(main())
