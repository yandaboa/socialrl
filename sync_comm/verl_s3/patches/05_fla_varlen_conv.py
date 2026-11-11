f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/models/transformers/qwen3_5.py"
s = open(f).read()
anchor = "def _packed_chunk_gated_delta_rule("
add = '''if os.environ.get("VERL_FLA_CONV", "0") == "1":
    _packed_causal_conv1d_loop = _packed_causal_conv1d_fallback

    def _packed_causal_conv1d_fallback(self, mixed_qkv, cu_seqlens, cu_seqlens_cpu=None):
        """FLA varlen causal conv1d (+SiLU) over the packed batch in one kernel, instead of one depthwise conv per
        sequence (MIOpen grouped conv was ~24% of actor fwd+bwd time on MI355X)."""
        from fla.modules.convolution import causal_conv1d as _fla_conv

        y, _ = _fla_conv(x=mixed_qkv.transpose(1, 2), weight=self.conv1d.weight.squeeze(1), bias=self.conv1d.bias,
                         activation="silu", cu_seqlens=cu_seqlens, cu_seqlens_cpu=cu_seqlens_cpu)
        return y.transpose(1, 2)


'''
if "VERL_FLA_CONV" not in s:
    assert s.count(anchor) == 1
    s = s.replace(anchor, add + anchor, 1)
    open(f, "w").write(s)
print("ok", "VERL_FLA_CONV" in s)
