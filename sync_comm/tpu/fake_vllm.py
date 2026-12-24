"""Stand-in for a vLLM server, for testing loop.py without an accelerator: answers /v1/completions (token-id prompts, streaming,
stop strings, token ids and log-probs back) with random words, ends about half of its answers with \\boxed{42} (so teams differ in
score when the test problems' answer is 42), and accepts the weight-reload calls. No model.  python fake_vllm.py --tok DIR --port 8399"""
import argparse, json, random, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ap = argparse.ArgumentParser(); ap.add_argument("--tok", required=True); ap.add_argument("--port", type=int, default=8399); ap.add_argument("--name", default="policy")
a = ap.parse_args()
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(a.tok); EOS = tok.convert_tokens_to_ids("<|im_end|>"); LOCK = threading.Lock(); STATE = {"reloads": []}
WORDS = "we count the pairs so that sum equals product of primes hence by symmetry the answer follows from induction on n modulo four".split()


def generate(body):
    rng = random.Random(body.get("seed", 0)); n = min(int(body.get("max_tokens", 16)), rng.randrange(20, 60))
    text = " ".join(rng.choice(WORDS) for _ in range(n)) + (" \\boxed{42}" if rng.random() < 0.5 else " \\boxed{7}")
    with LOCK:
        ids = tok(text, add_special_tokens=False).input_ids[:int(body.get("max_tokens", 16))]
    fin = "length" if len(ids) >= int(body.get("max_tokens", 16)) else "stop"
    if fin == "stop":
        ids.append(EOS)
    return ids, [-rng.random() for _ in ids], fin


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *x):
        pass

    def send(self, obj, code=200):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self.send({"data": [{"id": a.name}]} if self.path.endswith("/models") else STATE)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path.endswith("/collective_rpc"):
            STATE["reloads"].append(body.get("args")); return self.send({"results": [f"reloaded {body.get('args')}"]})
        if self.path.endswith("/reset_prefix_cache"):
            return self.send({})
        ids, lps, fin = generate(body)
        with LOCK:
            text = tok.decode(ids, skip_special_tokens=True)
        if not body.get("stream"):
            return self.send({"choices": [{"token_ids": ids, "text": text, "finish_reason": fin, "stop_reason": None, "logprobs": {"token_logprobs": lps}}]})
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()

        def chunk(s):
            d = s.encode(); self.wfile.write(f"{len(d):x}\r\n".encode() + d + b"\r\n")
        for i in range(0, len(ids), 8):
            last = i + 8 >= len(ids)
            chunk("data: " + json.dumps({"choices": [{"token_ids": ids[i:i + 8], "logprobs": {"token_logprobs": lps[i:i + 8]}, "finish_reason": fin if last else None, "stop_reason": None}]}) + "\n\n")
        chunk("data: [DONE]\n\n"); self.wfile.write(b"0\r\n\r\n")


ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
