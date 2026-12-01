#!/bin/bash
# LOCAL: final copy from an RL pod, verification, and termination. Nothing is terminated unless every file verifies.
#   1. logs, team records, sample transcripts and evaluation outputs -> DEST (rl_pull.sh)
#   2. model directories "name=path/on/pod ..." -> MODELS/name
#   3. md5 of every pulled file against the pod (ops/verify.py) and of every model.safetensors
#   4. terminate the pod (org API key first, CLI login as fallback). DRY=1 stops before step 4.
# Usage: rl_finish.sh HOST POD_ID DEST MODELS "name=/workspace/path ..."
here=$(dirname "$(readlink -f "$0")"); H=${1:?host}; ID=${2:?pod id}; D=${3:?dest}; M=${4:?models dest}; ORL=/home/yandabao/.local/bin/orl
bash $here/rl_pull.sh $H $D || exit 1
ok=1
for nm in $5; do
  n=${nm%%=*}; p=${nm#*=}; mkdir -p $M/$n
  a=$(timeout 300 ssh $H "md5sum $p/model.safetensors" | cut -d' ' -f1); b=$(md5sum $M/$n/model.safetensors 2>/dev/null | cut -d' ' -f1)
  if [ -z "$a" ] || [ "$a" != "$b" ]; then      # not copied yet (or incomplete): copy, then compare again
    timeout 3000 ssh -o ConnectTimeout=30 $H "cd $p && tar c ." | tar x -C $M/$n || ok=0
    b=$(md5sum $M/$n/model.safetensors | cut -d' ' -f1)
  fi
  [ -n "$a" ] && [ "$a" = "$b" ] && echo "$(date +%H:%M) model $n verified ($(du -sh $M/$n | cut -f1))" || { echo "MODEL MISMATCH $n"; ok=0; }
done
timeout 900 ssh $H "cd /workspace && find ckpt evals \( -path 'ckpt/*/ckpt' -o -path 'ckpt/*/hf' \) -prune -o -type f ! -name '*.parquet' ! -name 'serve.log' -print0 | xargs -0 md5sum" | python3 $here/verify.py $D | tail -4
[ ${PIPESTATUS[1]} = 0 ] || ok=0
if [ $ok = 1 ]; then
  [ "$DRY" = 1 ] && { echo "$(date) verified (dry run: not terminating)"; exit 0; }
  ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /tmp/rlfin.$$ 2>&1 ) || $ORL vms terminate $ID --yes > /tmp/rlfin.$$ 2>&1
  [ $? = 0 ] && echo "$(date) TERMINATED $H $ID" || echo "$(date) TERMINATE FAILED: $(tail -2 /tmp/rlfin.$$ | grep -vi key)"
else
  echo "$(date) verification failed: NOT terminating $H (the hard-deadline kill still will)"
fi
