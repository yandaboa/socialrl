"""Weight-sync buckets as file-backed mmaps in VERL_SHM_DIR instead of POSIX shared memory (/dev/shm).
Some pods have an 8 GB /dev/shm (container default, cannot be remounted), but each of the 4 colocated ranks needs one bucket
that holds the largest tensor (Qwen3.5-4B's fp32 embedding is 2.5 GB). With VERL_SHM_DIR unset, behaviour is unchanged.
The file object mirrors multiprocessing.shared_memory.SharedMemory: .buf (memoryview), .size, .close(), .unlink()."""
F = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/workers/rollout/vllm_rollout/bucketed_weight_transfer.py"
s = open(F).read()
if "VERL_SHM_DIR" not in s:
    helper = '''

class _FileShm:
    """[local patch] file-backed stand-in for SharedMemory, used when VERL_SHM_DIR is set."""
    def __init__(self, name, create=False, size=0):
        import mmap
        self._path = os.path.join(os.environ["VERL_SHM_DIR"], name)
        if create:
            self._fd = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
            os.ftruncate(self._fd, size)
        else:
            self._fd = os.open(self._path, os.O_RDWR)
        self.size = os.fstat(self._fd).st_size
        self._mmap = mmap.mmap(self._fd, self.size)
        self.buf = memoryview(self._mmap)
        self.name = name

    def close(self):
        if self.buf is not None:
            self.buf.release(); self.buf = None
        if self._mmap is not None:
            self._mmap.close(); self._mmap = None
        if self._fd >= 0:
            os.close(self._fd); self._fd = -1

    def unlink(self):
        try:
            os.unlink(self._path)
        except FileNotFoundError:
            pass


def _shm_cls():
    return _FileShm if os.environ.get("VERL_SHM_DIR") else shared_memory.SharedMemory

'''
    anchor = "\ndef create_shared_memory("
    assert anchor in s
    s = s.replace(anchor, helper + anchor, 1)
    old1 = '''        shm = shared_memory.SharedMemory(name=name, create=True, size=size)
    except FileExistsError:
        shm = shared_memory.SharedMemory(name=name)'''
    new1 = '''        shm = _shm_cls()(name=name, create=True, size=size)
    except FileExistsError:
        shm = _shm_cls()(name=name)'''
    old2 = '''    """Rebuild tensor from shared memory."""
    shm = shared_memory.SharedMemory(name=name)'''
    new2 = '''    """Rebuild tensor from shared memory."""
    shm = _shm_cls()(name=name)'''
    assert old1 in s and old2 in s
    s = s.replace(old1, new1, 1).replace(old2, new2, 1)
    open(F, "w").write(s)
    print("patched")
else:
    print("already patched")
