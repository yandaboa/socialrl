#!/bin/bash
# On a GPU pod (after s3_math/ops/rl_bringup.sh): start, or resume, a math RL run with the lean loop (loop.py + trainer.py) instead
# of verl: rollouts and the update run at the same time on different GPUs (SCHEDULE=lag1). Same arms and settings as
# s3_math/ops/rl_start.sh; the defaults are those of s3_math/NEXT_BATCH.md.
# Usage: RUN=name ARM=any_len|acc_len|poly_len|div_len|solo_len [MODEL=/workspace/ckpt/sft_r1/update_45] [SCHEDULE=lag1|sync] [OBJECTIVE=team_mean]
#        [STEPS=200 PROMPTS=8 MINI=4 OVERSAMPLE=16 FILTER_METRIC=own_score SEED=1 DIV_COUNT=all JUDGE=1 HELDOUT=all TEST_FREQ=20 SAVE_FREQ=10]
#        [TRAIN_GPUS=0 POLICY_GPUS=1 JUDGE_GPU=0 PORT0=8100] tpu/run_rl_gpu.sh
# Everything lives under the directory that holds sync_comm (/workspace on a pod; any directory on another machine, see ops/box_setup.sh).
# Two runs on one machine: give each its own GPUs and its own PORT0 (the judge listens on PORT0, the policy servers from PORT0+110).
#   TRAIN_GPUS   one GPU: float32 weights, gradients and Adam state on it (about 70 GB) plus the weights from before the last update;
#                several: sharded over them with FSDP2, one process per GPU, the micro-batches of a gradient step dealt out over them
#   POLICY_GPUS  one vLLM policy server each (weight reload after every update, MTP drafts and aiter attention on ROCm), with
#                POLICY_UTILS (share of the card for each) and POLICY_WEIGHTS (teams are dealt out in these proportions)
#   JUDGE_GPU    the approach judge (about 35 GB); it can share a GPU with the trainer or with a policy server; several (6,7): one server each
#   JUDGE_MODEL, JUDGE_VENV, JUDGE_ARGS   another judge model, the environment its vLLM lives in, and its server flags
#   SHARD=dp     several training GPUs with a whole model each instead of FSDP2 (faster; needs the GPUs to itself, about 120 GB)
#   POLICY_ARGS  more flags for the policy servers, e.g. "--prefill-schedule-interval 8": new prompts are admitted every 8th step only
#   STREAM_INTERVAL=16   the servers send tokens in groups of 16: with 1, the loop's single process limits generation to about 13k tokens/s
# Two GPUs (the default): generation needs more than one GPU's worth of work per step and the update less (measured on MI355X, Dec 17),
# so the training GPU also runs a small policy server: GPU 1 = policy server (2/3 of the teams) + judge, GPU 0 = trainer + policy server (1/3).
# Checkpoints: every SAVE_FREQ steps ckpt/step_N (bfloat16 weights, a Hugging Face model directory, 8.5 GB, all kept) and
# ckpt/resume_step_N (float32 weights + optimizer, 50 GB, newest only). RESUME_FREQ adds resume states in between.
# The settings of a run are written to its run.env on the first start; a restart (same RUN) reads them and continues from the newest
# resume state. ops/gpu_watchdog.sh restarts a run whose processes died; ops/gpu_stop.sh RUN stops one.
RUN=${RUN:?}; W=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd); O=$W/ckpt/$RUN; S=$W/sync_comm; mkdir -p $O/io $O/data $W/logs
. $([ -d $W/venv ] && echo $W/venv || echo $W/s3verl/venv)/bin/activate; export HF_HOME=$W/hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
ulimit -n $(ulimit -Hn) 2>/dev/null       # hundreds of streams per server; some machines start with 1024 open files
PLAT=$(command -v nvidia-smi > /dev/null && echo cuda || echo rocm)
if [ ! -f $O/run.env ]; then
  ARM=${ARM:-poly_len}; J=${JUDGE:-1}; [ $ARM = solo_len ] && J=0
  cp $S/s3_math/data/rl/*.parquet $O/data/
  [ "${HELDOUT:-all}" = all ] && { HELDOUT=all python3 $S/s3_math/difficulty_index.py val $S/s3_math/data/rl/val.parquet $O/data/val.parquet || exit 1; }
  cat > $O/run.env <<EOT
MODEL=${MODEL:-$W/ckpt/sft_r1/update_45} ARM=$ARM OBJECTIVE=${OBJECTIVE:-team_mean} DIV_COUNT=${DIV_COUNT:-all} JUDGE=$J SCHEDULE=${SCHEDULE:-lag1} STEPS=${STEPS:-200} PROMPTS=${PROMPTS:-8} MINI=${MINI:-4}
OVERSAMPLE=${OVERSAMPLE:-16} FILTER_METRIC=${FILTER_METRIC:-own_score} SEED=${SEED:-1} SAVE_FREQ=${SAVE_FREQ:-10} RESUME_FREQ=${RESUME_FREQ:-0} TEST_FREQ=${TEST_FREQ:-20} VAL_COUNT=${VAL_COUNT:-400}
TRAIN_GPUS=${TRAIN_GPUS:-0} POLICY_GPUS=${POLICY_GPUS:-1,0} POLICY_UTILS=${POLICY_UTILS:-0.80,0.28} POLICY_WEIGHTS=${POLICY_WEIGHTS:-2,1} JUDGE_GPU=${JUDGE_GPU:-1} JUDGE_UTIL=${JUDGE_UTIL:-0.13} SEQS=${SEQS:-512} INFLIGHT=${INFLIGHT:-64} MICRO_TOKENS=${MICRO_TOKENS:-32768} MTP=${MTP:-$([ $PLAT = rocm ] && echo 1 || echo 0)} MTP_TOKENS=${MTP_TOKENS:-2} PORT0=${PORT0:-8100} JUDGE_URL=${JUDGE_URL:-}
POLICY_ARGS="${POLICY_ARGS:-}"
SHARD=${SHARD:-fsdp2} STREAM_INTERVAL=${STREAM_INTERVAL:-1} JUDGE_MODEL=${JUDGE_MODEL:-$W/models/judge} JUDGE_VENV=${JUDGE_VENV:-} JUDGE_ARGS="${JUDGE_ARGS:---dtype bfloat16 --max-num-seqs 256 --max-num-batched-tokens 65536}"
EOT
fi
set -a; . $O/run.env; set +a; PORT0=${PORT0:-8100}; JP=$PORT0; PP=$((PORT0 + 110))
bash $S/tpu/ops/gpu_stop.sh $RUN quiet                    # whatever is left of an earlier start of this run
R=$(ls -d $O/ckpt/resume_step_* 2>/dev/null | grep -v '\.tmp$' | awk -F_ '{print $NF, $0}' | sort -n | tail -1 | cut -d' ' -f2)      # the newest resume state
N=0; RES=(); [ -n "$R" ] && { N=${R##*_}; RES=(--resume $R --start-step $N); }
rm -f $O/io/stop $O/io/trainer_ready.json $O/io/batch_*.pt $O/io/done_*.json $O/io/done_*.json.tmp; : > $O/pids      # a done file left by an earlier start would be taken for the answer to the same step
dev() { [ $PLAT = cuda ] && echo "CUDA_VISIBLE_DEVICES=$1" || echo "HIP_VISIBLE_DEVICES=$1 VLLM_ROCM_USE_AITER=1"; }     # never both on ROCm: the runtime aborts when they differ
ATTN=(); [ $PLAT = rocm ] && ATTN=(--attention-backend ROCM_AITER_UNIFIED_ATTN)
serve() {    # MODEL NAME PORT GPU MAX_LEN UTIL SEQS [more flags]
  local m=$1 n=$2 p=$3 g=$4 l=$5 u=$6 q=$7; shift 7
  env $(dev $g) VLLM_SERVER_DEV_MODE=1 PYTHONPATH=$S setsid nohup vllm serve $m --served-model-name $n --host 127.0.0.1 --port $p --dtype bfloat16 --max-model-len $l \
    --gpu-memory-utilization $u --max-num-seqs $q --enable-prefix-caching "${ATTN[@]}" "$@" > $O/serve_$p.log 2>&1 < /dev/null &
  echo $! >> $O/pids
}
up() { for p in "$@"; do ok=0; for t in $(seq 240); do curl -s -m 3 localhost:$p/v1/models > /dev/null 2>&1 && { ok=1; break; }; kill -0 $(tail -1 $O/pids) 2>/dev/null || [ $# -gt 1 ] || break; sleep 5; done
  [ $ok = 1 ] && echo "up :$p" || { echo "server on :$p did not start"; grep -E "Error|error" $O/serve_$p.log | tail -3; bash $S/tpu/ops/gpu_stop.sh $RUN quiet; exit 1; }; done; }
JURL=""; PORTS=""
# the judge first, and alone: a server sizes its cache from the memory that is free when it starts, so two servers starting on one
# GPU at the same time can leave the second without enough (seen Dec 17: the judge exited when the policy server won the race)
# JUDGE_URL=https://.../v1 (with JUDGE_API_KEY in the environment, never in run.env): use a judge hosted elsewhere and start none here
if [ "$JUDGE" = 1 ] && [ -n "${JUDGE_URL:-}" ]; then
  JURL=$JUDGE_URL; export JUDGE_API_KEY JUDGE_CONCURRENCY=${JUDGE_CONCURRENCY:-160}
  curl -s -f -m 20 -H "Authorization: Bearer ${JUDGE_API_KEY:-EMPTY}" ${JURL%%,*}/models > /dev/null || { echo "the judge at $JURL does not answer"; bash $S/tpu/ops/gpu_stop.sh $RUN quiet; exit 1; }
  echo "judge: $JURL"
elif [ "$JUDGE" = 1 ]; then
  i=0; JPORTS=""; for g in $(echo $JUDGE_GPU | tr , ' '); do p=$((JP + i)); i=$((i + 1)); JPORTS="$JPORTS $p"; JURL="$JURL,http://127.0.0.1:$p/v1"
    ( [ -n "${JUDGE_VENV:-}" ] && . $JUDGE_VENV/bin/activate
      env $(dev $g) setsid nohup vllm serve ${JUDGE_MODEL:-$W/models/judge} --served-model-name judge --host 127.0.0.1 --port $p --max-model-len 65536 --gpu-memory-utilization $JUDGE_UTIL \
        --enable-prefix-caching "${ATTN[@]}" ${JUDGE_ARGS:---dtype bfloat16 --max-num-seqs 256 --max-num-batched-tokens 65536} > $O/serve_$p.log 2>&1 < /dev/null & echo $! >> $O/pids ); done
  JURL=${JURL#,}; up $JPORTS; export JUDGE_CONCURRENCY=${JUDGE_CONCURRENCY:-160}
fi
SPEC=(); [ "$MTP" = 1 ] && SPEC=(--speculative-config "{\"method\":\"mtp\",\"num_speculative_tokens\":${MTP_TOKENS:-2}}")
TOK=(); [ -f $MODEL/tokenizer.json ] || TOK=(--tokenizer $W/models/base)
URLS=""; i=0; for g in $(echo $POLICY_GPUS | tr , ' '); do p=$((PP + i)); i=$((i + 1)); PORTS="$PORTS $p"
  u=$(echo $POLICY_UTILS | cut -d, -f$i); w=$(echo $POLICY_WEIGHTS | cut -d, -f$i); for k in $(seq ${w:-1}); do URLS="$URLS,http://127.0.0.1:$p/v1"; done
  serve $MODEL policy $p $g 16384 ${u:-0.5} $SEQS --max-num-batched-tokens ${POLICY_BATCH:-16384} --stream-interval ${STREAM_INTERVAL:-1} ${POLICY_ARGS:-} --limit-mm-per-prompt '{"image":0,"video":0}' --worker-extension-cls async_rl.weight_ext.WeightReloader "${SPEC[@]}" "${TOK[@]}"; done; URLS=${URLS#,}
up $PORTS
# the trainer starts once the servers hold their memory (a judge may share its GPU)
NT=$(echo $TRAIN_GPUS | tr , '\n' | wc -l); SH=none; LAUNCH=""
getent hosts $(hostname) > /dev/null || echo "127.0.0.1 $(hostname)" >> /etc/hosts 2>/dev/null      # torch's launcher hangs on a hostname that does not resolve (seen on the pods)
[ $NT -gt 1 ] && { SH=${SHARD:-fsdp2}; LAUNCH="-m torch.distributed.run --nproc_per_node=$NT"; }
cd $S/tpu       # each process below is started directly (not inside "a && b &"), so that $! is the process itself and its own process group
env $(dev $TRAIN_GPUS | cut -d' ' -f1) PLAT=cuda TRAIN_CHUNK=4096 setsid nohup python3 $LAUNCH trainer.py --model $MODEL --io $O/io --weights /dev/shm/${RUN}_weights --ckpt $O/ckpt \
  --micro-tokens $MICRO_TOKENS --len-step 512 --static 0 --shard $SH "${RES[@]}" > $O/trainer_$(date -u +%m%d_%H%M%S).log 2>&1 < /dev/null &
echo $! >> $O/pids
setsid nohup python3 loop.py --run $O --tok $W/models/base --policy-urls $URLS ${JURL:+--judge-url $JURL} --weights /dev/shm/${RUN}_weights --data $O/data/train.parquet --val $O/data/val.parquet \
  --arm $ARM --objective $OBJECTIVE --div-count $DIV_COUNT --judge $JUDGE --steps $STEPS --start-step $N --prompts $PROMPTS --mini $MINI --oversample $OVERSAMPLE --filter-metric $FILTER_METRIC --seed $SEED --schedule $SCHEDULE \
  --inflight $INFLIGHT --save-every $SAVE_FREQ --resume-every $RESUME_FREQ --val-every $TEST_FREQ --val-count $VAL_COUNT --val-before ${VAL_BEFORE:-1} >> $O/train.log 2>&1 < /dev/null &
echo $! >> $O/pids
sleep 1; echo "started $RUN from step $N: tail -f $O/train.log"
