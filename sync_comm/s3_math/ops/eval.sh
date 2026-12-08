#!/bin/bash
# On the pod: evaluate the policy served at URLS (served name "policy") under the plain prompt, unguided; judge on :8300.
# Usage: ops/eval.sh TAG URLS ["math500_val:100 polaris_test:300"]   (NOCOMM=1 adds the no-communication control)
TAG=${1:?}; U=${2:?}; SETS=${3:-"math500_val:100 polaris_test:300"}
cd /workspace/sync_comm/s3_math; O=/workspace/runs/eval/$TAG; mkdir -p $O
for s in $SETS; do n=${s%%:*}; c=${s##*:}
  python3 gen_teams.py --urls $U --tok ${TOK:-/workspace/models/base} --prompt m_plain --problems data/$n.jsonl --count $c --inflight ${INFLIGHT:-32} --out $O/plain_$n.jsonl | tail -1
  python3 metrics.py $O/plain_$n.jsonl --judge-url http://127.0.0.1:8300/v1 --out $O/plain_${n}_m.json > $O/plain_${n}_summary.txt 2>&1
  if [ "${NOCOMM:-0}" = 1 ]; then
    python3 gen_teams.py --urls $U --tok ${TOK:-/workspace/models/base} --prompt m_plain --no-comm 1 --problems data/$n.jsonl --count $c --inflight ${INFLIGHT:-32} --out $O/nocomm_$n.jsonl | tail -1
    python3 metrics.py $O/nocomm_$n.jsonl --out $O/nocomm_${n}_m.json > $O/nocomm_${n}_summary.txt 2>&1
  fi
done
echo EVAL_DONE $TAG
