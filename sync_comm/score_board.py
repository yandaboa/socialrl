"""Per-sample correctness for board/independent pkls. Usage: python score_board.py OUT_DIR  (scores every *.pkl lacking .scores.json)
Writes rows: set, idx, cond, correct[list 0/1], lens[list]."""
import glob, json, os, pickle, signal, sys
from multiprocessing import Pool


class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


_verify = None


def _init():
    global _verify
    from math_verify.metric import math_metric
    from math_verify.parser import ExprExtractionConfig, LatexExtractionConfig
    _verify = math_metric(gold_extraction_target=(LatexExtractionConfig(),), pred_extraction_target=(ExprExtractionConfig(), LatexExtractionConfig()))
    signal.signal(signal.SIGALRM, _alarm)


def _score(args):
    text, gt = args
    signal.alarm(1)
    try:
        s, _ = _verify([f"\\boxed{{{gt}}}"], [text])
        return int(float(s) > 0.5)
    except Exception:
        return 0
    finally:
        signal.alarm(0)


def main():
    out_dir = sys.argv[1]
    with Pool(96, initializer=_init) as pool:
        for f in sorted(glob.glob(f"{out_dir}/*.pkl")):
            dst = f.replace(".pkl", ".scores.json")
            if os.path.exists(dst):
                continue
            data = pickle.load(open(f, "rb"))
            flat = [(t, r["gt"]) for r in data for t in r["texts"]]
            scores = pool.map(_score, flat, chunksize=64)
            has0 = any(t is not None for r in data for t in r.get("texts0", []))
            scores0 = pool.map(_score, [(t or "", r["gt"]) for r in data for t in r["texts0"]], chunksize=64) if has0 else None
            k, res = 0, []
            for r in data:
                n = len(r["texts"])
                res.append({"set": r["set"], "idx": r["idx"], "cond": r.get("cond", "indep"), "correct": scores[k:k + n], "lens": r["lens"]} | ({"correct0": scores0[k:k + n]} if has0 else {}))
                k += n
            json.dump(res, open(dst, "w"))
            print("scored", os.path.basename(f), sum(sum(x["correct"]) for x in res) / sum(len(x["correct"]) for x in res), flush=True)


if __name__ == "__main__":
    main()
