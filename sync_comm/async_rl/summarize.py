import json, sys, time
rows = [json.loads(l) for l in open(sys.argv[1])]
tr = [r for r in rows if "acc" in r]; ev = [r for r in rows if any(k.startswith("eval_") for k in r)]
print("train steps:", len(tr), "first", time.strftime("%H:%M", time.gmtime(rows[0]["time"])), "last", time.strftime("%H:%M", time.gmtime(rows[-1]["time"])))
print(f"{'step':>4} {'acc':>6} {'pass8':>6} {'clust':>6} {'set':>6} {'sends':>6} {'recv':>6} {'push':>5} {'stop':>5} {'len':>5} {'deg':>5} {'loss':>9} {'clipfr':>7} {'kl':>9} {'gnorm':>7} {'t_step':>6}")
for r in tr:
    print(f"{r['step']:4d} {r['acc']:6.3f} {r['pass8']:6.3f} {r['clusters']:6.2f} {r['setscore']:6.3f} {r['sends']:6.2f} {r['recv']:6.2f} {r['pushes']:5.2f} {r['stop']:5.2f} {r['gen_tokens']:5.0f} {r['deg100']:5.3f} {r['loss']:9.2e} {r['clipfrac']:7.4f} {r['approx_kl']:9.2e} {r['grad_norm']:7.4f} {r['t_step']:6.0f}")
print("evals:")
for r in ev:
    v = "claim" if "eval_claim_acc" in r else "free"
    g = lambda k: r.get(f"eval_{v}_{k}")
    print(f"  step {r['step']:3d} {v:5s} acc={g('acc'):.3f} pass8={g('pass8'):.2f} clusters={g('clusters'):.2f} setscore={g('setscore'):.3f} sends={g('sends'):.2f} pushes={g('pushes'):.2f} stop={g('stop'):.2f} len={g('len'):.0f}")
