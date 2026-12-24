# Qwen3.8-27B judge endpoint: how to bring it back

This endpoint was the clustering judge for the s³ diversity runs (Nov 16 2026). It ran on pod `yanda-q38-judge`
(id 1700bf60-1d14-4ef8-a03a-326fd8b8ef06, 4x MI355X, $25.20/h). Endpoint: https://yanda-q38-judge-mwiuhms7.run.openrelay.inc/v1,
served model name `judge`. Auth is the org API key (`Authorization: Bearer ...`).

The engine was stopped on Nov 17 2026 so the pod could run the second training arm. The files here come
from `/workspace/judge_q38` on that pod; the launcher, the FP8 converter, the benchmark and `serve_forever.sh` are in `sync_comm/judge_engine`.

## What you need

- **Image:** `ghcr.io/yandaboa/vllm-openai-rocm@sha256:08a65c6da52f8d849251f0ae5199417badf0f383905b4546aecb13f235ad674f`.
  This is the same image as `mi355x-4b`, with vLLM 0.32.1rc1.dev36+ge68efc685 and torch 2.12.0+rocm10.0.0.
- **Weights:** `Qwen3.8-27B-FP8-PTPC` (30 GB), which is per-channel/per-token FP8 built by `make_ptpc.py` from `Qwen/Qwen3.8-27B`
  at revision 37561816e66b5b9153b1b64c10968c18c1e6f4a0. Identical copies (same `crc32.txt` md5 569c7523…) are kept on:
  - `yanda-q38-judge:/workspace/judge_q38/models/Qwen3.8-27B-FP8-PTPC` (left in place)
  - `mi355x-4b:/workspace/judge_q38/models/Qwen3.8-27B-FP8-PTPC`

## Restart on the same pod (about 5 minutes)

Run this once the training run there has stopped and its GPUs are free:

```bash
ssh q38-judge
cd /workspace/judge_q38 && ./serve_forever.sh start      # supervisor restarts vLLM if it exits
./serve_forever.sh status                                # "endpoint ready" after the compile and graph capture (~3-5 min)
```

The endpoint URL above comes back unchanged, because it is the pod's own URL and port 8100.

## Bring it up on a fresh pod

1. Create a 4x MI355X pod from the image above with at least 100 GB of `/workspace`, and expose port 8100.
2. Get the weights. Either copy `models/Qwen3.8-27B-FP8-PTPC` from one of the pods above, or rebuild it with `./build.sh`.
   `build.sh` downloads the bf16 model to `/workspace/hf_cache` and runs `make_ptpc.py` on GPU 0.
3. Copy the files to the pod. The scripts expect `sync_comm/judge_engine` under `/workspace/judge_q38` and `serve_forever.sh` at its top.
   Do this before step 2 if you rebuild the weights with `build.sh`. From the repository root, with HOST the pod:
   ```bash
   ssh HOST mkdir -p /workspace/judge_q38/logs /workspace/judge_q38/res
   tar czf - sync_comm/judge_engine | ssh HOST tar xzf - -C /workspace/judge_q38
   scp sync_comm/judge_endpoint_recipe/*.sh sync_comm/judge_engine/serve_forever.sh HOST:/workspace/judge_q38/
   ```
4. Run `./serve_forever.sh start`.

## Serving configuration

The full configuration is in `serve_judge.sh`:

- Data parallel 4, TP 1, one engine per GPU.
- `--kv-cache-dtype fp8`, prefix caching on.
- `max-model-len` 37,888, which allows a 34.8k-token prompt plus 3,072 output tokens.
- Chunk size 16,384; MTP with 2 speculative tokens.
- `VLLM_ROCM_USE_AITER=1` with `ROCM_AITER_UNIFIED_ATTN`.

Keep compile passes `fuse_norm_quant` and `fuse_act_quant` **off**. With them on, this model produces garbage on vLLM 0.32.

Measured throughput is about 84k prefill tokens/s across the 4 GPUs. A 512-agent training step costs about 30-35 s of judge time
with full-length solutions.

## Trainer side

```bash
REMOTE_JUDGE_URL=https://yanda-q38-judge-mwiuhms7.run.openrelay.inc/v1 JUDGE_API_KEY=... JUDGE_STRICT=2 bash run_verl_s3.sh
```

For background, see `sync_comm/judge_engine/README.md` and `sync_comm/judge_bench/REPORT.md`.
