#!/bin/bash
# On the pod: pass@K and approach diversity of ONE checkpoint (passk.py): serve it on the given GPUs with a judge replica beside
# each policy replica, run TEAMS independent teams per problem on every set, judge them, write the tables, stop the servers.
# Usage: ops/passk.sh MODEL_DIR TAG "0 1 2 3 4 5 6 7" team|solo [TEAMS=16] [SETS="polaris_test:300 aime25:30 beyondaime:100 minerva:272"]
#   team  the s^3 harness as in training: 4 agents with the message board; pass@K over K/4 teams
#   solo  no message board: every "team" is 4 independent samples of the model, so TEAMS=16 gives 64 samples per problem
# Output: /workspace/runs/passk/TAG/<set>.jsonl (rows without token ids), <set>.clusters.jsonl, <set>_passk.json; table on stdout.
# A rerun with the same TAG skips the teams that are already there. Training must not be running on these GPUs.
# Memory per card: POLICY_UTIL (default 0.50) for the policy, JUDGE_UTIL (default 0.18, needs about 30 GB) for the judge.
M=${1:?}; TAG=${2:?}; GPUS=${3:?}; MODE=${4:?}; TEAMS=${5:-16}; SETS=${6:-"polaris_test:300 aime25:30 beyondaime:100 minerva:272"}
case $MODE in team) NC=0;; solo) NC=1;; *) echo "MODE must be team or solo"; exit 1;; esac
W=$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd); . $([ -d $W/venv ] && echo $W/venv || echo $W/s3verl/venv)/bin/activate; ulimit -n $(ulimit -Hn) 2>/dev/null
cd $W/sync_comm/s3_math; O=$W/runs/passk/$TAG; mkdir -p $O      # W: the directory that holds sync_comm (/workspace on a pod)
[ -f $M/config.json ] || { echo "no model at $M"; exit 1; }
for s in $SETS; do [ -f data/${s%%:*}.jsonl ] || { python3 prep_eval_sets.py data || exit 1; break; }; done
# stop: kill this run's servers and wait until they are gone. A server takes seconds to exit after the signal and still answers
# on its port meanwhile; without the wait the next call on the same GPUs took it for its own server (ops/serve.sh: "already up")
# and then ran against nothing. For the same reason every call first clears whatever is on its ports.
stop() {
  local pids=""; for g in $GPUS; do for p in $((8210+g)) $((8300+g)); do pids="$pids $(pgrep -f "[v]llm serve.*--port $p ")"; done; done
  [ -n "$(echo $pids)" ] || return 0
  kill $pids 2>/dev/null; for i in $(seq 60); do alive=0; for x in $pids; do kill -0 $x 2>/dev/null && alive=1; done; [ $alive = 0 ] && break; sleep 2; done
  kill -9 $pids 2>/dev/null; sleep 3
}
stop
U=""; J=""
for g in $GPUS; do
  UTIL=${POLICY_UTIL:-0.50} SEQS=${SEQS:-384} bash ops/serve.sh $M policy $((8210+g)) $g &
  UTIL=${JUDGE_UTIL:-0.18} SEQS=256 TEXT_ONLY=1 EXTRA_ARGS="--max-num-batched-tokens 65536" bash ops/serve.sh ${JUDGE_MODEL:-$W/models/judge} judge $((8300+g)) $g 65536 &
  U="${U}http://127.0.0.1:$((8210+g))/v1,"; J="${J}http://127.0.0.1:$((8300+g))/v1,"
done; wait
for g in $GPUS; do for p in $((8210+g)) $((8300+g)); do curl -s -m 5 localhost:$p/v1/models > /dev/null || { echo "server on :$p did not start (see $W/logs/serve_$p.log)"; stop; exit 1; }; done; done
t0=$(date +%s)
for s in $SETS; do n=${s%%:*}; c=${s##*:}
  python3 gen_teams.py --urls $U --tok $M --prompt m_plain --no-comm $NC --problems data/$n.jsonl --count $c --teams-per $TEAMS --lean 1 \
    --inflight ${INFLIGHT:-48} --seed ${SEED:-0} --out $O/$n.jsonl | tail -1
  python3 passk.py $O/$n.jsonl --judge-urls $J --tag $TAG --set $n --strata data/rl/train_difficulty_index.json > $O/${n}_table.md 2> $O/${n}_passk.log || echo "passk.py failed on $n (see $O/${n}_passk.log)"
  echo "$n done after $(( $(date +%s) - t0 )) s"
done
stop
python3 passk.py --table $O
echo "PASSK_DONE $TAG in $(( $(date +%s) - t0 )) s"
