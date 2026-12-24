#!/bin/bash
# On the TPU VM (after vm_setup.sh): start, or resume, a math RL run. The TPU counterpart of s3_math/ops/rl_start.sh, same arms and settings.
# Usage: RUN=name ARM=any_len|acc_len|poly_len|div_len|solo_len [MODEL=~/work/ckpt/math/sft/update_45] [SCHEDULE=lag1|sync] [OBJECTIVE=team_mean]
#        [STEPS=200 PROMPTS=8 MINI=4 OVERSAMPLE=0 FILTER_METRIC=own_score SEED=1 DIV_COUNT=all JUDGE=] [TRAIN_CHIPS=0,1,2,3 POLICY_CHIPS=4,5,6 JUDGE_CHIP=7]
#        [SHARD=fsdp2|host COMPILE=0|1] [BUCKET=gs://weird-lab-research-tpu-runs/<name>/runs] tpu/run_rl.sh
# A chip serves one process: TRAIN_CHIPS run trainer.py (one process each; the float32 weights, gradients and optimizer state are
# sharded over them), each of POLICY_CHIPS runs a policy server, JUDGE_CHIP the approach judge (only when the arm uses it: give
# that chip to POLICY_CHIPS otherwise). The servers start from MODEL and load the trainer's weights before the first rollout.
# The settings of a run are written to its run.env on the first start; a restart reads them from there.
# Two machines (16 chips = two v6e-8; NOT yet run on hardware): on the second machine start only servers,
#     ROLE=servers MODEL=... POLICY_CHIPS=0,1,2,3,4,5,6 [JUDGE_CHIP=7] tpu/run_rl.sh          (prints EXTRA_POLICY_URLS= and REMOTE_JUDGE_URL=)
#   and on the first give those URLs and a bucket prefix for the weights:
#     EXTRA_POLICY_URLS=http://10.x.x.x:8210/v1,... REMOTE_WEIGHTS=gs://.../yanda/weights/RUN  RUN=... tpu/run_rl.sh
#   The trainer's machine uploads the weights after every update (8 GB) and the remote servers download them.
# Checkpoints: SAVE_FREQ=10 writes the bfloat16 weights (ckpt/step_N, 8 GB) and the resume state every 10 steps; RESUME_FREQ=5 writes
# the resume state (float32 weights + optimizer, 50 GB, newest only) every 5 steps in between. With BUCKET both go to the bucket.
# Resume: start it again with the same RUN. The newest resume state under runs/RUN/ckpt is used; on a new VM (Spot preemption)
# pass the same BUCKET and the run is restored from there first. With BUCKET set every saved checkpoint is copied to it.
if [ "${ROLE:-}" = servers ]; then   # second machine: policy servers only, reachable from the VPC
  W=$HOME/work; S=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); mkdir -p $W/logs; IP=$(hostname -I | awk '{print $1}'); i=0
  for c in $(echo ${POLICY_CHIPS:?} | tr , ' '); do p=$((8210 + i)); i=$((i + 1)); (cd $S/tpu && HOST=0.0.0.0 RELOAD=1 bash serve.sh ${MODEL:?} policy $p $c > $W/logs/up_$p.log 2>&1 &); done
  if [ -n "${JUDGE_CHIP:-}" ]; then JM=$(ls -d $W/hf_cache/hub/models--Qwen--Qwen3-4B-Instruct-2507/snapshots/*/ | head -1)
    (cd $S/tpu && HOST=0.0.0.0 TEXT_ONLY=1 SEQS=256 bash serve.sh $JM judge 8100 $JUDGE_CHIP 65536 > $W/logs/up_8100.log 2>&1 &); until grep -q -E "^(up|already up|FAILED)" $W/logs/up_8100.log 2>/dev/null; do sleep 5; done
    tail -1 $W/logs/up_8100.log; echo "REMOTE_JUDGE_URL=http://$IP:8100/v1"; fi
  for f in $(seq 0 $((i - 1))); do until grep -q -E "^(up|already up|FAILED)" $W/logs/up_$((8210 + f)).log 2>/dev/null; do sleep 5; done; tail -1 $W/logs/up_$((8210 + f)).log; done
  echo "EXTRA_POLICY_URLS=$(for f in $(seq 0 $((i - 1))); do printf "http://$IP:$((8210 + f))/v1,"; done | sed 's/,$//')"; exit 0
fi
RUN=${RUN:?}; W=$HOME/work; O=$W/runs/$RUN; S=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); P=$W/venv_train/bin/python; mkdir -p $O/io $W/logs
BASE=$(ls -d $W/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/*/ | head -1); JM=$(ls -d $W/hf_cache/hub/models--Qwen--Qwen3-4B-Instruct-2507/snapshots/*/ | head -1)
[ -n "${BUCKET:-}" ] && [ ! -f $O/run.env ] && gcloud storage ls $BUCKET/$RUN/run.env > /dev/null 2>&1 && { echo "restoring $RUN from $BUCKET"; gcloud storage rsync -r $BUCKET/$RUN $O -x '^ckpt/step_.*' > /dev/null 2>&1
  for d in $(ls -d $O/ckpt/resume_step_* 2>/dev/null); do [ -f $d/COMPLETE ] || rm -rf $d; done; }      # an upload cut off by the preemption is not a checkpoint
if [ ! -f $O/run.env ]; then
  ARM=${ARM:-any_len}; J=1; case $ARM in any_len|acc_len|solo_len) J=0;; esac; J=${JUDGE:-$J}
  cat > $O/run.env <<EOT
MODEL=${MODEL:-$W/ckpt/math/sft/update_45} ARM=$ARM OBJECTIVE=${OBJECTIVE:-team_mean} DIV_COUNT=${DIV_COUNT:-all} JUDGE=$J SCHEDULE=${SCHEDULE:-lag1} STEPS=${STEPS:-200} PROMPTS=${PROMPTS:-8} MINI=${MINI:-4}
OVERSAMPLE=${OVERSAMPLE:-0} FILTER_METRIC=${FILTER_METRIC:-own_score} SEED=${SEED:-1} SAVE_FREQ=${SAVE_FREQ:-10} TEST_FREQ=${TEST_FREQ:-10} VAL_COUNT=${VAL_COUNT:-100}
TRAIN_CHIPS=${TRAIN_CHIPS:-0,1,2,3} POLICY_CHIPS=${POLICY_CHIPS:-4,5,6} JUDGE_CHIP=${JUDGE_CHIP:-7} SEQS=${SEQS:-128} INFLIGHT=${INFLIGHT:-24} MICRO_TOKENS=${MICRO_TOKENS:-8192} BUCKET=${BUCKET:-} EXTRA_POLICY_URLS=${EXTRA_POLICY_URLS:-} REMOTE_WEIGHTS=${REMOTE_WEIGHTS:-} SHARD=${SHARD:-fsdp2} COMPILE=${COMPILE:-0} RESUME_FREQ=${RESUME_FREQ:-5} REMOTE_JUDGE_URL=${REMOTE_JUDGE_URL:-} VAL_BEFORE=${VAL_BEFORE:-1}
EOT
fi
set -a; . $O/run.env; set +a
R=$(ls -d $O/ckpt/resume_step_* 2>/dev/null | grep -v '\.tmp$' | awk -F_ '{print $NF, $0}' | sort -n | tail -1 | cut -d' ' -f2)      # the newest resume state
N=0; RES=(); [ -n "$R" ] && { N=${R##*_}; RES=(--resume $R --start-step $N); }
rm -f $O/io/stop $O/io/trainer_ready.json $O/io/batch_*.pt $O/io/done_*.json
# servers: all started at once (a cold start compiles for minutes), then waited for
JURL=""; [ "$JUDGE" = 1 ] && { if [ -n "$REMOTE_JUDGE_URL" ]; then JURL=$REMOTE_JUDGE_URL; else JURL=http://127.0.0.1:8100/v1; (cd $S/tpu && TEXT_ONLY=1 SEQS=256 bash serve.sh $JM judge 8100 $JUDGE_CHIP 65536 > $O/serve_judge.log 2>&1 &); fi; }
[ "$POLICY_CHIPS" = none ] && POLICY_CHIPS=""       # all policy servers on the other machine (EXTRA_POLICY_URLS)
URLS=""; i=0; for c in $(echo $POLICY_CHIPS | tr , ' '); do p=$((8210 + i)); i=$((i + 1)); URLS="$URLS,http://127.0.0.1:$p/v1"; (cd $S/tpu && RELOAD=1 bash serve.sh $MODEL policy $p $c > $O/serve_$p.log 2>&1 &); done; URLS=${URLS#,}${EXTRA_POLICY_URLS:+,$EXTRA_POLICY_URLS}
NT=$(echo $TRAIN_CHIPS | tr , '\n' | wc -l)
# SHARD=fsdp2: the TPU distributed backend (its environment comes from torch.tpu.distributed); SHARD=host: plain processes, a chip each (TPU_PIN)
TENV=""; [ "$SHARD" = host ] && TENV="export TPU_PIN=1" || TENV="$(TPU_VISIBLE_DEVICES=$TRAIN_CHIPS $P -m torch.tpu.distributed 2>/dev/null | sed 's/^/export /')"
(cd $S/tpu && eval "$TENV" && TPU_VISIBLE_DEVICES=$TRAIN_CHIPS PLAT=tpu HF_HOME=$W/hf_cache \
  TORCH_TPU_TIER2_COMPILATION_CACHE=$W/cache/tier2_train TORCH_TPU_TIER3_COMPILATION_CACHE_ROOT=$W/cache/tier3_train \
  setsid nohup $P -m torch.distributed.run --nproc_per_node=$NT trainer.py --model $MODEL --io $O/io --weights /dev/shm/${RUN}_weights --ckpt $O/ckpt --micro-tokens $MICRO_TOKENS \
  --shard $SHARD --compile $COMPILE "${RES[@]}" > $O/trainer_$(date -u +%m%d_%H%M%S).log 2>&1 < /dev/null &)
for f in $(ls $O/serve_*.log 2>/dev/null); do until grep -q -E "^(up|already up|FAILED)" $f 2>/dev/null; do sleep 5; done; tail -1 $f; done
grep -l FAILED $O/serve_*.log > /dev/null 2>&1 && { echo "a server did not start"; exit 1; }
AS=""; [ -n "$BUCKET" ] && AS="bash $S/tpu/ops/bucket_sync.sh $O $BUCKET/$RUN >> $O/bucket_sync.log 2>&1"
cd $S/tpu && HF_HOME=$W/hf_cache setsid nohup $P loop.py --run $O --tok $BASE --policy-urls $URLS ${JURL:+--judge-url $JURL} --weights /dev/shm/${RUN}_weights ${REMOTE_WEIGHTS:+--remote-weights $REMOTE_WEIGHTS} --arm $ARM --objective $OBJECTIVE \
  --div-count $DIV_COUNT --judge $JUDGE --steps $STEPS --start-step $N --prompts $PROMPTS --mini $MINI --oversample $OVERSAMPLE --filter-metric $FILTER_METRIC --seed $SEED --schedule $SCHEDULE \
  --inflight $INFLIGHT --save-every $SAVE_FREQ --resume-every $RESUME_FREQ --val-every $TEST_FREQ --val-count $VAL_COUNT --val-before $VAL_BEFORE ${AS:+--after-save "$AS"} >> $O/train.log 2>&1 < /dev/null &
sleep 1; echo "started $RUN from step $N: tail -f $O/train.log"
