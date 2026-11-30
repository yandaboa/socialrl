#!/bin/bash
# On the pod, at the end of a session: stop the given runs, then (in parallel, one GPU each) export + large final eval of each,
# then the pretrained model on the same eval set. Usage: endgame.sh N_PER_SPLIT RUN:GPU [RUN:GPU ...]
H=$(dirname "$(readlink -f "$0")"); N=${1:?n per split}; shift
bash $H/kill.sh $(for x in "$@"; do echo ${x%%:*}; done)
sleep 5
# After each run's final eval, the same GPU evaluates the pretrained model on that run's experiment (once per experiment).
mkdir -p /workspace/ckpt/pretrained; seen=""
for x in "$@"; do
  R=${x%%:*}; G=${x##*:}; E=$(python3 -c "import json;print(json.load(open('/workspace/ckpt/$R/data/meta.json'))['exp'])")
  mkdir -p /workspace/ckpt/$R/final_eval
  case " $seen " in *" $E "*) base="true";; *) seen="$seen $E"; base="bash $H/final_eval_base.sh $G $N $E > /workspace/ckpt/pretrained/run_$E.log 2>&1";; esac
  setsid nohup bash -c "bash $H/final_eval.sh $R $G $N > /workspace/ckpt/$R/final_eval/run.log 2>&1; $base" > /dev/null 2>&1 < /dev/null &
done
echo "endgame started $(date -u)"
