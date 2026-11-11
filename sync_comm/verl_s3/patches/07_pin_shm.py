"""verl weight transfer over shared memory: page-lock (hipHostRegister) the shm bucket on both sides so GPU<->host copies
use DMA (~30-50 GB/s) instead of pageable copies (~3.6 GB/s). Opt-in via VERL_PIN_SHM=1."""
f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/rollout/vllm_rollout/bucketed_weight_transfer.py"
s = open(f).read()
if "VERL_PIN_SHM" not in s:
    helper = '''

_PIN_SHM = os.environ.get("VERL_PIN_SHM", "0") == "1"


def _pin_buffer(owner, buf):
    """[local patch] page-lock a shared-memory bucket so device copies use DMA"""
    owner._pinned_ptr = None
    if _PIN_SHM and buf is not None and buf.device.type == "cpu":
        torch.cuda.cudart().cudaHostRegister(buf.data_ptr(), buf.numel() * buf.element_size(), 0)
        owner._pinned_ptr = buf.data_ptr()


def _unpin_buffer(owner):
    ptr = getattr(owner, "_pinned_ptr", None)
    if ptr is not None:
        torch.cuda.cudart().cudaHostUnregister(ptr)
        owner._pinned_ptr = None
'''
    anchor = "def create_shared_memory("
    assert s.count(anchor) == 1
    s = s.replace(anchor, helper.lstrip("\n") + "\n\n" + anchor, 1)
    old_send = "            buffer = torch.frombuffer(shm.buf, dtype=torch.uint8)\n"
    assert s.count(old_send) == 1
    s = s.replace(old_send, old_send + "            _pin_buffer(self, buffer)\n", 1)
    old_recv = "            buffer, shm = rebuild_shared_memory(shm_name, shm_size, dtype=torch.uint8)\n"
    assert s.count(old_recv) == 1
    s = s.replace(old_recv, old_recv + "            _pin_buffer(self, buffer)\n", 1)
    n = s.count("        if self.shm is not None:\n            self.shm.close()\n")
    assert n == 2, n
    s = s.replace("        if self.shm is not None:\n            self.shm.close()\n", "        _unpin_buffer(self)\n        if self.shm is not None:\n            self.shm.close()\n")
    assert "\nimport os" in s or "import os\n" in s
    open(f, "w").write(s)
print("pin patch ok", s.count("_pin_buffer(self, buffer)"), s.count("_unpin_buffer(self)"))
