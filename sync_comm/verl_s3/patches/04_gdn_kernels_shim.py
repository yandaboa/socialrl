f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/models/transformers/qwen3_5.py"
s = open(f).read()
anchor = "def qwen3_5_gated_delta_net_forward("
shim = '''def _ensure_gdn_kernels(self):
    # transformers>=5.1x keeps the GDN kernels as module functions, not module attributes; verl's packed forward
    # expects attributes.  Use FLA's varlen kernels and verl's per-segment conv fallback.
    if not hasattr(type(self), "chunk_gated_delta_rule"):
        from fla.ops.gated_delta_rule import chunk_gated_delta_rule, fused_recurrent_gated_delta_rule
        C = type(self)
        C.chunk_gated_delta_rule = staticmethod(chunk_gated_delta_rule)
        C.recurrent_gated_delta_rule = staticmethod(fused_recurrent_gated_delta_rule)
        C.causal_conv1d_fn = None
        C.causal_conv1d_update = None


'''
if "_ensure_gdn_kernels" not in s:
    s = s.replace(anchor, shim + anchor, 1)
    s = s.replace("    module = import_module(self.__class__.__module__)\n", "    _ensure_gdn_kernels(self)\n    module = import_module(self.__class__.__module__)\n", 1)
    open(f, "w").write(s)
print(s.count("_ensure_gdn_kernels"))
