#!/bin/bash
# LOCAL: babysit runs started with ops/run_then_eval.sh on a pod. Pull their data every 10 minutes; once every run has written ALL_DONE,
# do a last pull, pull the exported final models, verify the local copy file by file, and only then terminate the pod.
# A separately armed ops/kill_pod.sh (hard deadline) covers the case where this never completes.
# Usage: H=<ssh host> ID=<pod id> finish_and_kill.sh RUN [RUN ...]
here=$(dirname "$(readlink -f "$0")"); D=/home/yandabao/socialrl/sync_comm/results/graph_marl; ORL=/home/yandabao/.local/bin/orl; export H
term() { $ORL vms terminate $ID --yes > /tmp/fk_out.$$ 2>&1 || ( set -a; . /home/yandabao/socialrl/polyepo/.env; set +a; $ORL vms terminate $ID --yes > /tmp/fk_out.$$ 2>&1 ); }
while true; do
  bash $here/pull_runs.sh
  ok=1; for R in "$@"; do timeout 40 ssh -o ConnectTimeout=20 $H "test -f /workspace/ckpt/$R/ALL_DONE" || ok=0; done
  [ $ok = 1 ] && break
  sleep 600
done
echo "$(date) all runs done: final pull"; bash $here/pull_runs.sh full; bash $here/pull_models.sh "$@"
timeout 300 ssh $H "cd /workspace/ckpt && find $* \( -name ckpt -o -name hf \) -prune -o -type f ! -name '*.parquet' -print0 | xargs -0 md5sum" > /tmp/fk_pod.$$
( cd $D && find "$@" -type f -print0 | xargs -0 md5sum ) > /tmp/fk_loc.$$
# Compare by file name in Python: `join` on the two lists broke on Nov 30 2026 (the pod and this PC sort differently), reported
# files as missing that were not, and left the pod running idle for 2.5 hours.
read missing differ <<< "$(python3 - /tmp/fk_pod.$$ /tmp/fk_loc.$$ <<'PY'
import sys
rd = lambda p: {l.split(None, 1)[1].strip(): l.split()[0] for l in open(p) if len(l.split()) >= 2}
P, L = rd(sys.argv[1]), rd(sys.argv[2])
print(sum(k not in L for k in P), sum(k in L and P[k] != L[k] for k in P))
PY
)"
echo "$(date) verify: $(wc -l < /tmp/fk_pod.$$) pod files, $missing missing locally, $differ different"
if [ -s /tmp/fk_pod.$$ ] && [ "$missing" = 0 ] && [ "$differ" = 0 ]; then
  term && echo "$(date) TERMINATED $ID" || echo "$(date) TERMINATE FAILED: $(tail -2 /tmp/fk_out.$$ | grep -vi key)"
else
  echo "$(date) local copy incomplete: NOT terminating (the hard-deadline kill_pod.sh still will)"
fi
