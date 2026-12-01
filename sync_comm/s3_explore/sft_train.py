"""Supervised fine-tuning on exploration demonstrations (paper Appendix L; spec sections 2, 7, 8).

  python sft_train.py --model Qwen/Qwen3-1.7B --train data/demos/social_train.jsonl --val data/demos/social_val.jsonl --out runs/social

Reported settings (Appendix L / I): Qwen3-1.7B, thinking on, 50 updates, each on 8 packed sequences of up to 32,768 tokens,
AdamW, learning rate 1e-5, no weight decay.
Proposed settings (not given by the paper for SFT): full fine-tune, constant learning rate with no warm-up, betas (0.9, 0.999),
eps 1e-8, gradient clipping at norm 1.0, loss = mean cross-entropy over the supervised tokens of the update, BF16 forward and
backward with FP32 parameters and optimizer state, checkpoints at updates 10, 25 and 50.

One optimizer update consumes 8 packs in total (not 8 per GPU); the gradient is accumulated over the histories of those packs,
one history per forward pass (see sft_data.py for why that equals attention-isolated packing). The logits are computed only at
supervised positions, which changes nothing in the loss and avoids a tokens x 152k-vocabulary softmax over the whole history."""
import argparse
import copy
import hashlib
import json
import os
import time

import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

from sft_data import load_histories, make_packs, pack_stats


def history_loss(model, h, dev, amp):
    """Sum of cross-entropy over the supervised tokens of one history."""
    ids = torch.tensor([h["ids"]], device=dev)
    mask = torch.tensor(h["mask"], device=dev, dtype=torch.bool)
    with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=amp and dev.type == "cuda"):
        hid = model.model(input_ids=ids).last_hidden_state[0]           # [T, H]
        pos = mask[1:].nonzero(as_tuple=True)[0]                        # hidden state t predicts token t + 1
        logits = model.lm_head(hid[pos])
    return F.cross_entropy(logits.float(), ids[0, 1:][pos], reduction="sum")


@torch.no_grad()
def evaluate(model, hists, dev, amp):
    model.eval()
    tot = sum(history_loss(model, h, dev, amp).item() for h in hists)
    model.train()
    return tot / sum(h["n_sup"] for h in hists)


def save(model, tok, path, meta):
    os.makedirs(path, exist_ok=True)
    m = copy.deepcopy(model).to("cpu", torch.bfloat16)
    m.config.use_cache = True
    m.save_pretrained(path, safe_serialization=True); tok.save_pretrained(path)
    json.dump(meta, open(os.path.join(path, "sft_meta.json"), "w"), indent=1)
    del m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--revision", default=None); ap.add_argument("--train", required=True); ap.add_argument("--val", default="")
    ap.add_argument("--out", required=True); ap.add_argument("--updates", type=int, default=50); ap.add_argument("--packs", type=int, default=8); ap.add_argument("--max-seq", type=int, default=32768)
    ap.add_argument("--lr", type=float, default=1e-5); ap.add_argument("--weight-decay", type=float, default=0.0); ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--save", default="10,25,50"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--grad-ckpt", type=int, default=1, help="gradient checkpointing (same gradients, less memory)")
    ap.add_argument("--param-dtype", default="float32", choices=["float32", "bfloat16"], help="bfloat16 only for smoke tests on small GPUs")
    ap.add_argument("--limit", type=int, default=0, help="smoke test: use only the first N histories")
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    os.makedirs(a.out, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(a.model, revision=a.revision)
    train = load_histories(a.train, tok, a.limit or None)
    val = load_histories(a.val, tok, a.limit or None) if a.val else []
    dev, amp = torch.device(a.device), a.param_dtype == "float32"
    model = AutoModelForCausalLM.from_pretrained(a.model, revision=a.revision, dtype=getattr(torch, a.param_dtype)).to(dev)
    model.config.use_cache = False
    if a.grad_ckpt:
        model.gradient_checkpointing_enable()
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=a.weight_decay)
    packs, epochs = make_packs(train, a.updates * a.packs, a.max_seq, a.seed)
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
    cfg = {**vars(a), "reported": {"model": "Qwen/Qwen3-1.7B", "thinking": True, "updates": 50, "packed_sequences_per_update": 8, "max_sequence_tokens": 32768, "optimizer": "AdamW",
                                   "learning_rate": 1e-5, "weight_decay": 0.0},
           "proposed": {"objective": "offline_supervised_cross_entropy", "parameter_update": "full_finetune", "precision": "bf16 autocast" if amp else a.param_dtype,
                        "optimizer_state_precision": a.param_dtype, "adam_betas": [0.9, 0.999], "adam_epsilon": 1e-8, "scheduler": "constant", "warmup_updates": 0, "max_grad_norm": a.clip,
                        "loss_reduction": "mean_over_supervised_tokens", "effective_batch_unit": "packed_sequence", "histories_per_forward": 1},
           "model_commit": getattr(model.config, "_commit_hash", None), "train_sha256": sha(a.train), "val_sha256": sha(a.val) if a.val else None,
           "train_histories": len(train), "val_histories": len(val), "passes_over_data_started": epochs, "torch": torch.__version__, "device_name": torch.cuda.get_device_name(dev) if dev.type == "cuda" else "cpu"}
    json.dump(cfg, open(os.path.join(a.out, "run_config.json"), "w"), indent=1)
    saves = {int(x) for x in a.save.split(",") if x}
    log = open(os.path.join(a.out, "train_log.jsonl"), "a")

    def emit(row):
        log.write(json.dumps(row) + "\n"); log.flush(); print(json.dumps(row), flush=True)

    if val:
        emit({"update": 0, "val_loss": evaluate(model, val, dev, amp)})
    seen = set()
    for u in range(1, a.updates + 1):
        t0 = time.time()
        mine = packs[(u - 1) * a.packs:u * a.packs]
        stats = [pack_stats(train, p, a.max_seq) for p in mine]
        n_sup = sum(s["supervised"] for s in stats)
        opt.zero_grad(set_to_none=True)
        tot = 0.0
        for p in mine:
            for i in p:
                loss = history_loss(model, train[i], dev, amp)
                (loss / n_sup).backward()
                tot += loss.item(); seen.add(i)
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), a.clip if a.clip > 0 else float("inf")).item()
        opt.step()
        row = {"update": u, "loss": tot / n_sup, "grad_norm": gn, "histories": sum(s["histories"] for s in stats), "context_tokens": sum(s["tokens"] for s in stats),
               "supervised_tokens": n_sup, "pack_occupancy": sum(s["occupancy"] for s in stats) / len(stats), "distinct_histories_seen": len(seen), "seconds": round(time.time() - t0, 1),
               "gpu_gb": round(torch.cuda.max_memory_allocated(dev) / 2 ** 30, 1) if dev.type == "cuda" else None}
        if u in saves or u == a.updates:
            if val:
                row["val_loss"] = evaluate(model, val, dev, amp)
            save(model, tok, os.path.join(a.out, f"update_{u}"), {"update": u, **{k: cfg[k] for k in ("model", "revision", "model_commit", "train_sha256", "lr", "seed")}})
        emit(row)
    open(os.path.join(a.out, "DONE"), "w").write(f"{a.updates} updates\n")


if __name__ == "__main__":
    main()
