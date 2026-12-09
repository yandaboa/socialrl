"""Problem lists of the three extra evaluation sets Poly-EPO reports on, in the format of data/polaris_test.jsonl.

  python prep_eval_sets.py [OUT_DIR=data]

  aime25.jsonl      math-ai/aime25            30 problems
  beyondaime.jsonl  ByteDance-Seed/BeyondAIME 100 problems
  minerva.jsonl     math-ai/minervamath       272 problems

Same sources as polyepo/examples/polyepo_data_preprocess/{aime25,beyondaime,minerva}.py. The problem text is stored without an
instruction suffix: the s^3 harness adds its own, as for Polaris. Needs the `datasets` package and access to Hugging Face."""
import json, os, sys
import datasets

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
for name, repo, q in (("aime25", "math-ai/aime25", "problem"), ("beyondaime", "ByteDance-Seed/BeyondAIME", "problem"), ("minerva", "math-ai/minervamath", "question")):
    ds = datasets.load_dataset(repo, "default")
    split = "test" if "test" in ds else list(ds)[0]
    rows = [{"id": f"{name}/{i}", "problem": str(r[q]).strip(), "answer": str(r["answer"]).strip()} for i, r in enumerate(ds[split])]
    with open(os.path.join(out, f"{name}.jsonl"), "w") as f:
        f.write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    print(f"{name}: {len(rows)} problems ({repo}, split {split})")
