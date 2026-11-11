"""vLLM worker extension: reload policy weights from a directory of safetensors files (HF checkpoint names).
Server: --worker-extension-cls async_rl.weight_ext.WeightReloader (PYTHONPATH=/root/work/sync_comm), VLLM_SERVER_DEV_MODE=1.
Trainer: POST /collective_rpc {"method": "load_weights_from", "args": ["/path/to/dir"]}  then POST /reset_prefix_cache."""
import glob, os, time


class WeightReloader:
    def load_weights_from(self, path):
        from safetensors import safe_open
        import torch
        t0 = time.time()
        files = sorted(glob.glob(os.path.join(path, "*.safetensors")))
        model = self.model_runner.model

        def it():
            for f in files:
                with safe_open(f, framework="pt", device="cpu") as sf:
                    for k in sf.keys():
                        yield k, sf.get_tensor(k)
        loaded = model.load_weights(it())
        torch.cuda.synchronize()
        return f"reloaded {len(files)} files, {len(loaded) if loaded is not None else '?'} params in {time.time() - t0:.1f}s"
