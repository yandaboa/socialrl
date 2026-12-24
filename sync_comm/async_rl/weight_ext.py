"""vLLM worker extension: reload policy weights from a directory of safetensors files (HF checkpoint names).
Server: --worker-extension-cls async_rl.weight_ext.WeightReloader (PYTHONPATH=/root/work/sync_comm), VLLM_SERVER_DEV_MODE=1.
Trainer: POST /collective_rpc {"method": "load_weights_from", "args": ["/path/to/dir"]}  then POST /reset_prefix_cache.
The path may be a gs:// prefix (downloaded to /dev/shm first), for servers on another machine than the trainer."""
import glob, os, time


class WeightReloader:
    def load_weights_from(self, path):
        from safetensors import safe_open
        import torch
        t0 = time.time()
        if path.startswith("gs://"):       # a server on another machine than the trainer: fetch the weights from the bucket first
            import shutil, subprocess
            local = os.path.join("/dev/shm", "weights_" + str(os.getpid())); shutil.rmtree(local, ignore_errors=True); os.makedirs(local)
            subprocess.run(["gcloud", "storage", "cp", "-r", path.rstrip("/") + "/*", local], check=True, capture_output=True)
            path = local
        files = sorted(glob.glob(os.path.join(path, "*.safetensors")))
        model = self.model_runner.model

        def it():
            for f in files:
                with safe_open(f, framework="pt", device="cpu") as sf:
                    for k in sf.keys():
                        yield k, sf.get_tensor(k)
        loaded = model.load_weights(it())
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        elif torch.accelerator.is_available():      # other accelerators (TPU)
            torch.accelerator.synchronize()
        return f"reloaded {len(files)} files, {len(loaded) if loaded is not None else '?'} params in {time.time() - t0:.1f}s"
