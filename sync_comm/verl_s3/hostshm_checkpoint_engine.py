"""Single-node weight transfer for verl's separate_async trainer: trainer rank 0 writes the weights into one /dev/shm file,
every rollout replica's checkpoint worker maps it and hands the tensors to its vLLM server (verl's bucketed shm push).
verl's built-in backends for separate trainer/rollout need NCCL (RCCL rejects the group here: every process sees all
GPUs), NIXL or Mooncake; on one node shared memory is enough.

Use: actor_rollout_ref.rollout.checkpoint_engine.backend=hostshm
     actor_rollout_ref.rollout.checkpoint_engine.custom_backend_module=hostshm_checkpoint_engine   (on PYTHONPATH)
Per update: prepare (master picks a session name) -> build_topology (everyone learns it) -> send_weights writes
/dev/shm/verl_hostshm_<session>.bin and then, atomically, .json with (name, dtype, shape, offset) -> receivers wait for the
.json, map the file and yield CPU tensors -> finalize unlinks.  Floating-point weights are cast to rollout_dtype (bf16)
on the GPU before the copy, which halves the bytes moved."""
import asyncio, json, mmap, os, time, uuid

import torch

from verl.checkpoint_engine.base import CheckpointEngine, CheckpointEngineRegistry

SHM = "/dev/shm"
CAP = int(os.environ.get("HOSTSHM_CAP_GB", "40")) << 30      # sparse upper bound of the file; truncated to the real size


@CheckpointEngineRegistry.register("hostshm")
class HostShmCheckpointEngine(CheckpointEngine):
    def __init__(self, bucket_size: int, is_master: bool = False, rollout_dtype: str = "bfloat16", **kwargs):
        self.bucket_size, self.is_master = bucket_size, is_master
        self.rollout_dtype = getattr(torch, rollout_dtype) if rollout_dtype else None
        self.session, self.rank, self._map, self._fd = None, None, None, None

    def prepare(self):
        return {"session": uuid.uuid4().hex[:12] if self.is_master else None}

    @classmethod
    def build_topology(cls, actor_wg_world_size, rollout_world_size, metadata):
        session = metadata[0]["session"]
        assert session is not None, "actor rank 0 must be the checkpoint engine master"
        return ({"rank": list(range(actor_wg_world_size)), "session": [session] * actor_wg_world_size},
                {"rank": [-1] * rollout_world_size, "session": [session] * rollout_world_size})

    def init_process_group(self, rank, session):
        self.rank, self.session = rank, session

    def _paths(self):
        base = os.path.join(SHM, f"verl_hostshm_{self.session}")
        return base + ".bin", base + ".json"

    def finalize(self):
        self._map = None
        if self._fd is not None:
            os.close(self._fd); self._fd = None
        if self.is_master and self.session:
            for p in self._paths():
                try:
                    os.unlink(p)
                except FileNotFoundError:
                    pass
        self.session = None

    @torch.no_grad()
    async def send_weights(self, weights, global_steps=None):
        if not self.is_master:          # producing each weight can be collective over the actor group: walk the generator
            for _ in weights:
                pass
            return {}
        t0 = time.time()
        bin_path, meta_path = self._paths()
        fd = os.open(bin_path, os.O_CREAT | os.O_RDWR, 0o600)
        os.ftruncate(fd, CAP)
        mm = mmap.mmap(fd, CAP)
        buf = torch.frombuffer(mm, dtype=torch.uint8)
        meta, off = [], 0
        for name, w in weights:
            if self.rollout_dtype is not None and w.is_floating_point() and w.dtype != self.rollout_dtype:
                w = w.to(self.rollout_dtype)
            flat = w.contiguous().view(-1).view(torch.uint8)
            n = flat.numel()
            assert off + n <= CAP, "raise HOSTSHM_CAP_GB"
            buf[off:off + n].copy_(flat)
            meta.append([name, str(w.dtype).split(".")[-1], list(w.shape), off, n])
            off += (n + 63) // 64 * 64
            if len(meta) % 64 == 0:
                await asyncio.sleep(0)
        del buf
        mm.close()
        os.ftruncate(fd, off)
        os.close(fd)
        with open(meta_path + ".tmp", "w") as f:
            json.dump({"global_steps": global_steps, "size": off, "tensors": meta}, f)
        os.rename(meta_path + ".tmp", meta_path)
        return {"weight_sync/hostshm_write_s": time.time() - t0, "weight_sync/hostshm_gb": off / 2**30}

    async def receive_weights(self, global_steps=None):
        bin_path, meta_path = self._paths()
        t0 = time.time()
        while not os.path.exists(meta_path):
            if time.time() - t0 > 900:
                raise TimeoutError(f"hostshm: no weights at {meta_path}")
            await asyncio.sleep(0.05)
        meta = json.load(open(meta_path))
        self._fd = os.open(bin_path, os.O_RDWR)
        self._map = mmap.mmap(self._fd, meta["size"])
        buf = torch.frombuffer(self._map, dtype=torch.uint8)
        for name, dtype, shape, off, n in meta["tensors"]:
            yield name, buf[off:off + n].view(getattr(torch, dtype)).view(shape)
