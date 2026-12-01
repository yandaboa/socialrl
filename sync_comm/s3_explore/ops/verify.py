"""LOCAL: compare md5 sums of the pod's files (stdin: `md5sum` lines relative to /workspace/s3x) with the local copies.
Usage: ssh POD 'cd /workspace/s3x && find ... | xargs md5sum' | python verify.py LOCAL_DIR [LOCAL_MODELS_DIR]   -> exit 0 only if every file matches."""
import hashlib, os, sys
roots = sys.argv[1:]
n = bad = 0
for line in sys.stdin:
    h, p = line.rstrip("\n").split(None, 1); p = p.lstrip("*").removeprefix("./")
    cands = [os.path.join(roots[0], p)] + ([os.path.join(roots[1], p.removeprefix("runs/"))] if len(roots) > 1 else [])
    f = next((c for c in cands if os.path.isfile(c)), None)
    n += 1
    if f is None:
        bad += 1; print("MISSING", p)
    else:
        m = hashlib.md5()
        with open(f, "rb") as fh:
            for blk in iter(lambda: fh.read(1 << 22), b""):
                m.update(blk)
        if m.hexdigest() != h:
            bad += 1; print("DIFFERENT", p)
print(f"verify: {n} pod files, {bad} missing or different")
sys.exit(0 if n > 0 and bad == 0 else 1)
