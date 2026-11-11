f = "/workspace/s3verl/venv/lib/python3.12/site-packages/verl/models/transformers/qwen3_5.py"
s = open(f).read()
s = s.replace('if self.layer_type == "linear_attention":', 'if getattr(self, "layer_type", None) or getattr(self, "block_type", None) == "linear_attention":' if False else 'if (getattr(self, "layer_type", None) or self.block_type) == "linear_attention":')
s = s.replace('elif self.layer_type == "full_attention":', 'elif (getattr(self, "layer_type", None) or self.block_type) == "full_attention":')
open(f, "w").write(s)
print(s.count("self.layer_type"), s.count("block_type"))
