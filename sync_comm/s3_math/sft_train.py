"""Supervised fine-tuning of Qwen3.5-4B(-Base) on the filtered protocol demonstrations (filter_bc.py output).

  python sft_train.py --model BASE_DIR --train runs/r1/sft.jsonl --val runs/r1/sft_val.jsonl --out runs/r1/sft --updates 60

Same recipe as the maze SFT (s3_explore/sft_train.py; the paper's Appendix L): AdamW, learning rate 1e-5, no weight decay, each
update on --packs packed sequences of up to --max-seq tokens (a pack = whole histories, each run as its own sequence), constant
learning rate, gradient clipping 1.0, loss = mean cross-entropy over the supervised tokens of the update (the agent's own
tokens; histories of similar length share a forward pass of up to --batch-tokens padded positions), BF16 autocast with FP32 parameters. Checkpoints are complete HF model directories (BF16 weights) that vLLM and the RL
trainer load directly; tensors the base checkpoint does not hold (the unused multi-token-prediction head) are not written."""
import argparse, glob, json, os, random, shutil, time
import torch
from concurrent.futures import ThreadPoolExecutor
import torch.nn.functional as F
from safetensors.torch import save_file
from transformers import AutoConfig, AutoModelForImageTextToText


def load(path, limit=0):
    rows = [json.loads(l) for l in open(path)]
    return rows[:limit] if limit else rows


def make_packs(hists, n_packs, max_tokens, seed):
    rng, queue, packs, epochs = random.Random(f"{seed}|pack"), [], [], 0
    while len(packs) < n_packs:
        if len(queue) < 49:
            o = list(range(len(hists))); rng.shuffle(o); queue += o; epochs += 1
        pack = [queue.pop(0)]; used = hists[pack[0]]["n"]; i = 0
        while i < min(48, len(queue)):
            if used + hists[queue[i]]["n"] <= max_tokens and queue[i] not in pack:
                used += hists[queue[i]]["n"]; pack.append(queue.pop(i))
            else:
                i += 1
        packs.append(pack)
    return packs, epochs


def batches(hists, idx, bucket, max_tokens):
    """group histories of similar length so that one padded batch holds at most max_tokens positions"""
    out, cur, L = [], [], 0
    for i in sorted(idx, key=lambda i: hists[i]["n"]):
        Li = -(-hists[i]["n"] // bucket) * bucket
        if cur and Li * (len(cur) + 1) > max_tokens:
            out.append(cur); cur = []
        cur.append(i); L = Li
    return out + ([cur] if cur else [])


def batch_loss(model, hs, dev, bucket, scale=None, head_chunk=1024):
    """sum of cross-entropy over the supervised tokens of a batch of histories, right-padded to a multiple of `bucket` (causal
    model: padding cannot change earlier positions). With `scale` it also back-propagates scale x loss. The output layer is run
    over head_chunk positions at a time and its gradient is collected at the hidden states first: the logits of all supervised
    positions at once (about 2,000 per history x 248k vocabulary entries) would not fit beside the weights."""
    L = -(-max(len(h["ids"]) for h in hs) // bucket) * bucket
    ids = torch.zeros((len(hs), L), dtype=torch.long, device=dev); mask = torch.zeros((len(hs), L), dtype=torch.bool, device=dev)
    for b, h in enumerate(hs):
        ids[b, :len(h["ids"])] = torch.tensor(h["ids"], device=dev); mask[b, :len(h["mask"])] = torch.tensor(h["mask"], dtype=torch.bool, device=dev)
    bi, pi = mask[:, 1:].nonzero(as_tuple=True); tgt = ids[:, 1:][bi, pi]
    with torch.autocast(dev.type, dtype=torch.bfloat16):
        hid = model.model(input_ids=ids).last_hidden_state
    sel = hid[bi, pi]; leaf = sel.detach().requires_grad_(scale is not None); tot = 0.0
    for k in range(0, len(tgt), head_chunk):
        with torch.autocast(dev.type, dtype=torch.bfloat16):
            logits = model.lm_head(leaf[k:k + head_chunk])
        l = F.cross_entropy(logits.float(), tgt[k:k + head_chunk], reduction="sum"); tot += l.item()
        if scale is not None:
            (l * scale).backward()
    if scale is not None:
        sel.backward(leaf.grad)
    return tot


@torch.no_grad()
def evaluate(model, hists, dev, bucket, max_tokens=16384):
    model.eval()
    tot = sum(batch_loss(model, [hists[i] for i in b], dev, bucket) for b in batches(hists, range(len(hists)), bucket, max_tokens))
    model.train()
    return tot / sum(h["n_sup"] for h in hists)


def save(model, keys, base, out):
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(base):
        if not f.endswith(".safetensors") and f != "model.safetensors.index.json" and os.path.isfile(os.path.join(base, f)):
            shutil.copy(os.path.join(base, f), out)
    # the Base tokenizer's end-of-sequence token is <|endoftext|>, but a chat turn (and every demonstration) ends with <|im_end|>:
    # without this file vLLM does not stop there and the policy runs on into invented turns
    tc = json.load(open(os.path.join(base, "tokenizer.json")))
    ids = {t["content"]: t["id"] for t in tc["added_tokens"]}
    json.dump({"eos_token_id": [ids["<|im_end|>"], ids["<|endoftext|>"]], "pad_token_id": ids["<|endoftext|>"]}, open(os.path.join(out, "generation_config.json"), "w"))
    sd = model.state_dict()
    save_file({k: sd[k].detach().to(torch.bfloat16).cpu().contiguous() for k in sorted(keys)}, os.path.join(out, "model.safetensors"), metadata={"format": "pt"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="directory of the base checkpoint"); ap.add_argument("--train", required=True); ap.add_argument("--val", default="")
    ap.add_argument("--out", required=True); ap.add_argument("--updates", type=int, default=60); ap.add_argument("--packs", type=int, default=8); ap.add_argument("--max-seq", type=int, default=32768)
    ap.add_argument("--lr", type=float, default=1e-5); ap.add_argument("--weight-decay", type=float, default=0.0); ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--save", default="20,40,60"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--bucket", type=int, default=512); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--grad-ckpt", type=int, default=1); ap.add_argument("--batch-tokens", type=int, default=16384, help="padded positions per forward pass")
    ap.add_argument("--workers", default="", help="comma-separated devices that run the passes on BF16 copies, e.g. cuda:0,cuda:1")
    a = ap.parse_args()
    torch.manual_seed(a.seed); os.makedirs(a.out, exist_ok=True)
    train = load(a.train, a.limit); val = load(a.val, a.limit) if a.val else []
    dev = torch.device(a.device)
    model = AutoModelForImageTextToText.from_pretrained(a.model, dtype=torch.float32, config=AutoConfig.from_pretrained(a.model))
    if a.grad_ckpt:
        model.gradient_checkpointing_enable()
    model.config.use_cache = False
    model.to(dev); model.train()
    base_keys = set()
    for f in glob.glob(os.path.join(a.model, "*.safetensors")):
        from safetensors import safe_open
        with safe_open(f, "pt") as sf:
            base_keys |= set(sf.keys())
    keys = base_keys & set(model.state_dict().keys())
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=a.weight_decay)
    # --workers: BF16 copies of the model on other GPUs run the forward and backward passes (the passes use BF16 arithmetic under
    # autocast anyway); their gradients are summed in FP32 on --device, which holds the FP32 weights and the optimizer state and
    # sends the updated weights back after every step. Without --workers everything runs on --device.
    wdevs = [torch.device(x) for x in a.workers.split(",") if x]; reps = []
    for d in wdevs:
        r = AutoModelForImageTextToText.from_pretrained(a.model, dtype=torch.bfloat16, config=AutoConfig.from_pretrained(a.model))
        if a.grad_ckpt:
            r.gradient_checkpointing_enable()
        r.config.use_cache = False; r.to(d); r.train(); reps.append(dict(r.named_parameters()) | {"": r})
    names = [n for n, p in model.named_parameters() if p.requires_grad]; main = dict(model.named_parameters())
    pool = ThreadPoolExecutor(max(1, len(reps)))
    run_models, run_devs = ([r[""] for r in reps], wdevs) if reps else ([model], [dev])

    def sync():
        with torch.no_grad():
            for r in reps:
                for n in names:
                    r[n].copy_(main[n])

    def step_grads(idx, n_sup):
        """forward and backward over the histories idx on all run models; leaves the summed gradient on the main model"""
        bts = sorted(batches(train, idx, a.bucket, a.batch_tokens), key=lambda b: -len(b) * train[b[-1]]["n"]); share = [[] for _ in run_models]; load_ = [0] * len(run_models)
        for bt in bts:
            k = load_.index(min(load_)); share[k].append(bt); load_[k] += len(bt) * train[bt[-1]]["n"]
        tot = sum(pool.map(lambda k: sum(batch_loss(run_models[k], [train[i] for i in bt], run_devs[k], a.bucket, scale=1.0 / n_sup) for bt in share[k]), range(len(run_models))))
        if reps:
            for n in names:
                g = None
                for r in reps:
                    if r[n].grad is not None:
                        x = r[n].grad.to(dev, torch.float32); g = x if g is None else g + x; r[n].grad = None
                main[n].grad = g
        return tot

    packs, epochs = make_packs(train, a.updates * a.packs, a.max_seq, a.seed)
    json.dump({**vars(a), "train_histories": len(train), "val_histories": len(val), "passes_started": epochs, "params_b": sum(p.numel() for p in params) / 1e9,
               "checkpoint_tensors": len(keys), "base_tensors": len(base_keys), "torch": torch.__version__, "device_name": torch.cuda.get_device_name(dev) if dev.type == "cuda" else "cpu"}, open(os.path.join(a.out, "run_config.json"), "w"), indent=1)
    saves = {int(x) for x in a.save.split(",") if x}
    log = open(os.path.join(a.out, "train_log.jsonl"), "a")

    def emit(row):
        log.write(json.dumps(row) + "\n"); log.flush(); print(json.dumps(row), flush=True)

    if val:
        emit({"update": 0, "val_loss": evaluate(run_models[0], val, run_devs[0], a.bucket, a.batch_tokens)})
    seen = set()
    for u in range(1, a.updates + 1):
        t0 = time.time(); mine = packs[(u - 1) * a.packs:u * a.packs]
        n_sup = sum(train[i]["n_sup"] for p in mine for i in p); n_tok = sum(train[i]["n"] for p in mine for i in p)
        opt.zero_grad(set_to_none=True)
        idx = [i for p in mine for i in p]; tot = step_grads(idx, n_sup); seen.update(idx)
        gn = torch.nn.utils.clip_grad_norm_(params, a.clip if a.clip > 0 else float("inf")).item()
        if not torch.isfinite(torch.tensor(gn)):
            raise RuntimeError(f"non-finite gradient norm at update {u}")
        opt.step(); sync()
        row = {"update": u, "loss": tot / n_sup, "grad_norm": gn, "histories": sum(len(p) for p in mine), "context_tokens": n_tok, "supervised_tokens": n_sup,
               "distinct_histories_seen": len(seen), "seconds": round(time.time() - t0, 1), "gpu_gb": round(max(torch.cuda.max_memory_allocated(d) for d in [dev] + wdevs) / 2 ** 30, 1) if dev.type == "cuda" else 0}
        if u in saves or u == a.updates:
            if val:
                row["val_loss"] = evaluate(run_models[0], val, run_devs[0], a.bucket, a.batch_tokens)
            save(model, keys, a.model, os.path.join(a.out, f"update_{u}"))
        emit(row)
    open(os.path.join(a.out, "DONE"), "w").write(f"{a.updates} updates\n")


if __name__ == "__main__":
    main()
