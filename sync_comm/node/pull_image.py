"""Pull a Docker Hub image into a plain directory (no docker on the node). Usage: pull_image.py REPO TAG DEST"""
import json, os, sys, tarfile, urllib.request, time
repo, tag, dest = sys.argv[1], sys.argv[2], sys.argv[3]
tok = json.load(urllib.request.urlopen(f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull"))["token"]
H = {"Authorization": f"Bearer {tok}", "Accept": ", ".join(["application/vnd.docker.distribution.manifest.v2+json", "application/vnd.docker.distribution.manifest.list.v2+json",
                                                                 "application/vnd.oci.image.manifest.v1+json", "application/vnd.oci.image.index.v1+json"])}


def get(url, raw=False):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=600)
    return r if raw else json.load(r)


m = get(f"https://registry-1.docker.io/v2/{repo}/manifests/{tag}")
if "manifests" in m:
    d = [x for x in m["manifests"] if x["platform"].get("architecture") == "amd64" and x["platform"].get("os") == "linux"][0]["digest"]
    m = get(f"https://registry-1.docker.io/v2/{repo}/manifests/{d}")
cfg = get(f"https://registry-1.docker.io/v2/{repo}/blobs/{m['config']['digest']}")
json.dump(cfg, open(dest + ".config.json", "w"))
os.makedirs(dest, exist_ok=True)
print("layers", len(m["layers"]), "total GB", sum(l["size"] for l in m["layers"]) / 2**30, flush=True)
for i, l in enumerate(m["layers"]):
    t0 = time.time()
    path = f"{dest}.layer{i}.tar"
    if os.path.exists(path + ".extracted"):
        continue
    if not os.path.exists(path + ".done"):
        with get(f"https://registry-1.docker.io/v2/{repo}/blobs/{l['digest']}", raw=True) as r, open(path, "wb") as f:
            while True:
                b = r.read(1 << 24)
                if not b:
                    break
                f.write(b)
        open(path + ".done", "w").close()
    print(f"layer {i} {l['size'] / 2**30:.2f} GB downloaded {time.time() - t0:.0f}s", flush=True)
    with tarfile.open(path, "r:*") as tf:
        for mem in tf:
            base = os.path.basename(mem.name)
            if base.startswith(".wh."):
                if base != ".wh..wh..opq":
                    tgt = os.path.join(dest, os.path.dirname(mem.name), base[4:])
                    if os.path.lexists(tgt):
                        os.system(f"rm -rf '{tgt}'")
                continue
            try:
                tf.extract(mem, dest, numeric_owner=True, filter="fully_trusted")
            except Exception as e:
                print("skip", mem.name, e)
    os.remove(path)
    open(path + ".extracted", "w").close()
    print(f"layer {i} extracted {time.time() - t0:.0f}s", flush=True)
print("DONE", flush=True)
