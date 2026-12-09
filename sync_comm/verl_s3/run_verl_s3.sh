#!/bin/bash
# s^3 coord_min Poly-EPO RL on verl 0.9.1 (FSDP actor + vLLM rollout on the 4 GPUs of mi355x-4); one judge replica per GPU.
# MODE selects verl's v1 trainer loop; the agent loop, reward, optimisation settings and logging are the same in all three:
#   sync            rollout and training alternate on all GPUs; a step waits for every team of its batch.
#   colocate_async  same GPUs, partial rollouts: (1+WARMUP) batches are in flight, a step trains on the first PROMPTS
#                   finished teams, unfinished ones are paused during training and resume on the new weights.
#   separate_async  TRAIN_GPUS train, the other GPUs generate without pause; weights are pushed after every step
#                   (WEIGHT_BACKEND, default hostshm = hostshm_checkpoint_engine.py, one /dev/shm file); HYBRID=True also puts lendable rollout replicas on the training GPUs.
#   Async knobs: WARMUP (batches prefetched), MAX_STALE / STALE_STRATEGY (policy versions a team may span: drop | wait).
# BUCKET_MB: weight-sync bucket size (default 4096); use 1024 on pods whose /dev/shm is only 8 GB (q38-judge), or the rollout engine dies of SIGBUS.
# Speed settings (see SPEEDUPS in README_S3VERL.md): streamed pieces, aiter unified attention, MTP x2 drafts, fla varlen conv,
# fused linear+logprob, 64k-token micro-batches.
# Same optimisation as async_rl/run_rl_pod.sh: 64 teams x 8, 2 mini-batches, lr 1e-6, clip 0.2/0.28, dual clip 3, grad clip 0.3,
# seq-mean-token-sum-norm over the response cap, allowance 6144, response cap RESP_CAP=8192 (was 12288 up to step 260); eval = 100 MATH-500 problems x 1 team of 8.
S=/workspace/sync_comm; V=$S/verl_s3; OUT=${OUT:-/workspace/ckpt/s3verl}; mkdir -p $OUT/teams
source /workspace/s3verl/venv/bin/activate
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export PYTHONPATH=$V:$S:$S/async_rl CLUSTER_PROMPTS=$S/cluster_prompts.py S3_LOG_DIR=$OUT/teams
export VERL_FORCE_SHM=1 VERL_DROP_TIED_LMHEAD=1 VERL_FLA_CONV=${FLA_CONV:-1} RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES=1 VLLM_ROCM_USE_AITER=${AITER:-1} S3_STREAM=${STREAM:-1} S3_EARLY_LOGPROB=${EARLY_LOGPROB:-0} S3_EARLY_CHUNK=${EARLY_CHUNK:-8} VERL_PIN_SHM=${PIN_SHM:-0} TOKENIZERS_PARALLELISM=false VERL_FSDP_STRATEGY=${FSDP_STRATEGY:-}
# VERL_SHM_DIR (patch 12): put the weight-sync buckets in files there instead of /dev/shm (pods with an 8 GB /dev/shm)
[ -n "${VERL_SHM_DIR:-}" ] && { export VERL_SHM_DIR; mkdir -p $VERL_SHM_DIR; rm -f $VERL_SHM_DIR/verl_weights_*; }
# PLAT=cuda (NVIDIA pods; default rocm): no ROCm attention backend for rollout or judge, judge replicas pinned with CUDA_VISIBLE_DEVICES.
PLAT=${PLAT:-rocm}
[ $PLAT = cuda ] && unset RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES      # on CUDA Ray gives every worker its own device (ordinal 0)
# GPUS (ROCm): pin the run to these GPUs so that several runs can share a pod; Ray then gives each worker its device, as on CUDA.
[ $PLAT = rocm ] && [ -n "${GPUS:-}" ] && { export HIP_VISIBLE_DEVICES=$GPUS; unset RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES CUDA_VISIBLE_DEVICES; }
if [ $PLAT = cuda ]; then ATTN_ARG="+actor_rollout_ref.model.override_config.attn_implementation=sdpa"; JATTN=""; else ATTN_ARG="+actor_rollout_ref.rollout.engine_kwargs.vllm.attention_backend=${ROLLOUT_ATTN:-ROCM_AITER_UNIFIED_ATTN}"; JATTN="--attention-backend ${JUDGE_ATTN:-ROCM_AITER_UNIFIED_ATTN}"; fi
MODE=${MODE:-sync}; NGPU=${NGPU:-4}; # batch: PROMPTS problems x TEAMS_PER teams x TEAM_N agents (default 16 x 8 x 4 = 512 agents/step), MINI problems per gradient step.
# Nov 11-14 runs used PROMPTS=32 MINI=16 (1024 agents/step); halved on Nov 15 by halving the problems, keeping 8 teams per problem.
# TEAMS_PER > 1: team-level reward with a leave-one-out baseline over the other teams of the problem (S3_OBJECTIVE=team_loo).
# The runs up to step 260 were PROMPTS=64 MINI=32 TEAM_N=8 TEAMS_PER=1 (per-agent Poly-EPO advantage inside one team of 8).
PROMPTS=${PROMPTS:-16}; MINI=${MINI:-8}; TEAM_N=${TEAM_N:-4}; TEAMS_PER=${TEAMS_PER:-8}; export S3_TEAM_N=$TEAM_N S3_TEAMS_PER_PROBLEM=$TEAMS_PER
# TEAM_SCORE: what a team is scored on. set = mean correctness x distinct clusters / team size; acc = mean correctness only (no diversity term)
export S3_TEAM_SCORE=${TEAM_SCORE:-set} S3_DIV_COUNT=${DIV_COUNT:-all}
# Judge-free MARL baselines (Nov 17): TEAM_SCORE=any (1 if any member is correct) | any_len (s^3 paper: any x (1 - LEN_LAMBDA x min(1, team tokens / (TEAM_N x L))),
# L = allowance + final-answer budget = 7168); OBJECTIVE=team_grpo = the paper's advantage (team reward standardised over the problem's teams).
# JUDGE=0 skips the clustering judge entirely; SAVE_ALL_VAL=1 keeps every eval transcript for offline judging.
export S3_OBJECTIVE=${OBJECTIVE:-$([ $TEAMS_PER -gt 1 ] && echo team_loo || echo member)} S3_JUDGE=${JUDGE:-1} S3_LEN_LAMBDA=${LEN_LAMBDA:-0.25} S3_SAVE_ALL_VAL=${SAVE_ALL_VAL:-0}
# Judge view: JUDGE_MAX_CHARS characters of each solution (0 = full generation, the default since Nov 15); JUDGE_VIEW head|tail when truncating.
# JUDGE_STRICT=1|2 appends team rules (judge only the mathematics carried out) to the Poly-EPO clustering rubric; 2 = v2 (Nov 16), which
# also stops repetition/filler from sending a solution to cluster 100 (recommended).
export S3_JUDGE_VIEW=${JUDGE_VIEW:-head} S3_JUDGE_MAX_CHARS=${JUDGE_MAX_CHARS:-0} S3_JUDGE_STRICT=${JUDGE_STRICT:-0}
# NO_COMM=1: control without communication (no message tools; a "team" is TEAM_N independent samples). Same reward and batch shape.
export S3_NO_COMM=${NO_COMM:-0}
# Protocol: OPENING=1 adds the opening round (each agent posts its plan, then sees the others'); PIECE = tokens between notification
# checks; PROMPT = coord_min (runs up to Nov 12) | who | coord (team-strategy prompts, see gen_s3.py)
export S3_OPENING=${OPENING:-0} S3_PIECE=${PIECE:-1024} S3_PROMPT=${PROMPT:-coord_min}
# response cap = generated + injected tokens after the prompt; the harness stops an agent before it (no truncation in training)
RESP_CAP=${RESP_CAP:-8192}; export S3_RESP_MAX=$RESP_CAP
ASYNC_ARGS="trainer.v1.sampler.max_off_policy_threshold=${MAX_STALE:-4} trainer.v1.sampler.max_off_policy_strategy=${STALE_STRATEGY:-drop}"
case $MODE in
  sync) TRAIN_GPUS=$NGPU; MODE_ARGS="trainer.v1.trainer_mode=sync" ;;
  colocate_async) TRAIN_GPUS=$NGPU; FREE_CACHE=${FREE_CACHE:-False}
    MODE_ARGS="trainer.v1.trainer_mode=colocate_async trainer.v1.colocate_async.num_warmup_batches=${WARMUP:-1} $ASYNC_ARGS" ;;
  separate_async) TRAIN_GPUS=${TRAIN_GPUS:-2}; ROLLOUT_GPUS=$((NGPU - TRAIN_GPUS)); FREE_CACHE=${FREE_CACHE:-False}
    GPU_UTIL=${GPU_UTIL:-0.8}; MAX_SEQS=${MAX_SEQS:-512}
    MODE_ARGS="trainer.v1.trainer_mode=separate_async trainer.v1.separate_async.num_warmup_batches=${WARMUP:-1} \
      trainer.v1.separate_async.parameter_sync_step=$((PROMPTS / MINI)) trainer.v1.separate_async.hybrid_rollout.enable_switch=${HYBRID_SWITCH:-False} \
      actor_rollout_ref.hybrid_engine=${HYBRID:-False} actor_rollout_ref.rollout.nnodes=1 actor_rollout_ref.rollout.n_gpus_per_node=$ROLLOUT_GPUS \
      actor_rollout_ref.rollout.checkpoint_engine.backend=${WEIGHT_BACKEND:-hostshm} actor_rollout_ref.rollout.checkpoint_engine.custom_backend_module=hostshm_checkpoint_engine $ASYNC_ARGS" ;;
  *) echo "unknown MODE=$MODE"; exit 1 ;;
esac
echo "MODE=$MODE train_gpus=$TRAIN_GPUS rollout_gpus=${ROLLOUT_GPUS:-colocated} problems=$PROMPTS x $TEAMS_PER teams x $TEAM_N agents, mini=$MINI, cap=$RESP_CAP"
MODEL=${MODEL_PATH:-$(ls -d $HF_HOME/hub/models--Qwen--Qwen3.5-4B/snapshots/*| head -1)}   # MODEL_PATH: start from other weights (e.g. fsdp_ckpt_to_hf.py output)
[ -f $OUT/data/val.parquet ] || python3 $V/prep_data.py $OUT/data
# Judge: REMOTE_JUDGE_URL (OpenAI-compatible, served model name "judge"; key in JUDGE_API_KEY) or local replicas, one per GPU in JUDGE_GPUS
# (ports 8100+gpu, Qwen3-4B-Instruct-2507); the agent loop round-robins over the URLs.
if [ "${JUDGE:-1}" = 0 ]; then
  echo "no judge (JUDGE=0)"
elif [ -n "${REMOTE_JUDGE_URL:-}" ]; then
  export JUDGE_URL=$REMOTE_JUDGE_URL
  curl -s -m 20 -H "Authorization: Bearer ${JUDGE_API_KEY:-EMPTY}" ${REMOTE_JUDGE_URL%/}/models | grep -q '"judge"' || { echo "remote judge not reachable"; exit 1; }
else
JUDGE_GPUS=${JUDGE_GPUS:-0 1 2 3}; JURLS=()
for g in $JUDGE_GPUS; do
  p=$((8100+g)); JURLS+=("http://127.0.0.1:$p/v1")
  if ! curl -s -m 3 localhost:$p/v1/models >/dev/null; then
    env HIP_VISIBLE_DEVICES=$g $([ $PLAT = cuda ] && echo CUDA_VISIBLE_DEVICES=$g) nohup vllm serve ${JUDGE_MODEL:-Qwen/Qwen3-4B-Instruct-2507} --served-model-name judge --host 127.0.0.1 --port $p --dtype bfloat16 \
      --gpu-memory-utilization ${JUDGE_UTIL:-0.1} --max-model-len 65536 --max-num-seqs 256 --max-num-batched-tokens ${JUDGE_MAXB:-65536} --enable-prefix-caching $JATTN > $OUT/judge_$g.log 2>&1 &
  fi
done
export JUDGE_URL=$(IFS=,; echo "${JURLS[*]}")
for i in $(seq 120); do ok=1; for u in "${JURLS[@]}"; do curl -s -m 3 ${u%/v1}/v1/models >/dev/null || ok=0; done; [ $ok = 1 ] && break; sleep 10; done
[ $ok = 1 ] || { echo "judge failed"; exit 1; }
fi
echo "judge up $(date -u)"
# OVERSAMPLE=N (more than PROMPTS): dynamic sampling. Every step rolls out N problems at once, drops those where FILTER_METRIC is the
# same for all teams, and trains on PROMPTS of the rest (oversample_sampler.py). FILTER_METRIC=own_score (default): the arm's team score
# before the length discount, so a problem is dropped only when length would be the only source of advantage (any_len: all teams
# succeed or all fail; acc_len: the same number of correct agents in every team; poly_len / div_len: in practice all teams fail).
# FILTER_METRIC=any_correct is the Dec 8 2026 filter for every arm.
OS_ARGS=""
if [ "${OVERSAMPLE:-0}" -gt "$PROMPTS" ]; then export S3_OVERSAMPLE=$OVERSAMPLE S3_FILTER_METRIC=${FILTER_METRIC:-own_score}
  OS_ARGS="data.gen_batch_size=1 trainer.v1.sampler.custom_sampler.path=$V/oversample_sampler.py trainer.v1.sampler.custom_sampler.name=OversampleBuffer"; fi
cd $OUT
python3 -m verl.trainer.main_ppo \
  algorithm.adv_estimator=grpo algorithm.norm_adv_by_std_in_grpo=False algorithm.use_kl_in_reward=False \
  data.train_files=$OUT/data/train.parquet data.val_files=$OUT/data/val.parquet \
  data.train_batch_size=$PROMPTS data.val_batch_size=${VAL_BATCH:-100} data.max_prompt_length=2048 data.max_response_length=$RESP_CAP \
  data.filter_overlong_prompts=False data.truncation=error data.shuffle=True data.seed=${DATA_SEED:-1} data.dataloader_num_workers=2 \
  actor_rollout_ref.model.path=$MODEL actor_rollout_ref.model.use_remove_padding=True actor_rollout_ref.model.enable_gradient_checkpointing=${GRAD_CKPT:-True} \
  actor_rollout_ref.model.use_fused_kernels=${FUSED:-True} actor_rollout_ref.model.fused_kernel_options.impl_backend=triton \
  actor_rollout_ref.actor.optim.lr=1e-6 actor_rollout_ref.actor.optim.weight_decay=0.01 \
  actor_rollout_ref.actor.ppo_mini_batch_size=$MINI actor_rollout_ref.actor.use_dynamic_bsz=True \
  actor_rollout_ref.actor.ppo_max_token_len_per_gpu=${ACTOR_MAX_TOK:-65536} \
  actor_rollout_ref.actor.clip_ratio_low=0.2 actor_rollout_ref.actor.clip_ratio_high=0.28 actor_rollout_ref.actor.clip_ratio_c=3.0 \
  actor_rollout_ref.actor.grad_clip=0.3 actor_rollout_ref.actor.ppo_epochs=1 \
  actor_rollout_ref.actor.loss_agg_mode=seq-mean-token-sum-norm actor_rollout_ref.actor.loss_scale_factor=$RESP_CAP \
  actor_rollout_ref.actor.use_kl_loss=False actor_rollout_ref.actor.entropy_coeff=0 actor_rollout_ref.actor.use_torch_compile=${COMPILE:-False} \
  actor_rollout_ref.actor.fsdp_config.param_offload=False actor_rollout_ref.actor.fsdp_config.optimizer_offload=False \
  actor_rollout_ref.actor.fsdp_config.reshard_after_forward=${RESHARD:-True} actor_rollout_ref.actor.fsdp_config.forward_prefetch=${PREFETCH:-False} \
  actor_rollout_ref.actor.fsdp_config.use_no_sync_for_gradient_accumulation=${NOSYNC:-False} \
  actor_rollout_ref.rollout.name=vllm actor_rollout_ref.rollout.mode=async actor_rollout_ref.rollout.tensor_model_parallel_size=1 \
  actor_rollout_ref.rollout.gpu_memory_utilization=${GPU_UTIL:-0.45} actor_rollout_ref.rollout.max_model_len=16384 \
  actor_rollout_ref.rollout.max_num_seqs=${MAX_SEQS:-512} actor_rollout_ref.rollout.max_num_batched_tokens=${MAXBATCH:-16384} \
  actor_rollout_ref.rollout.enforce_eager=${EAGER:-False} actor_rollout_ref.rollout.free_cache_engine=${FREE_CACHE:-True} \
  $ATTN_ARG \
  actor_rollout_ref.rollout.load_format=auto actor_rollout_ref.rollout.disable_log_stats=False actor_rollout_ref.rollout.skip_tokenizer_init=False \
  actor_rollout_ref.model.mtp.enable=${MTP:-True} actor_rollout_ref.model.mtp.enable_rollout=${MTP:-True} actor_rollout_ref.model.mtp.enable_train=False \
  actor_rollout_ref.model.mtp.method=mtp actor_rollout_ref.model.mtp.num_speculative_tokens=${MTP_TOKENS:-2} \
  actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=${BUCKET_MB:-4096} actor_rollout_ref.rollout.calculate_log_probs=True actor_rollout_ref.rollout.n=$((TEAM_N * TEAMS_PER)) \
  actor_rollout_ref.rollout.log_prob_use_dynamic_bsz=True actor_rollout_ref.rollout.log_prob_max_token_len_per_gpu=${LOGP_MAX_TOK:-65536} \
  actor_rollout_ref.rollout.val_kwargs.n=$TEAM_N actor_rollout_ref.rollout.val_kwargs.do_sample=True \
  actor_rollout_ref.rollout.val_kwargs.temperature=1.0 actor_rollout_ref.rollout.val_kwargs.top_p=1.0 \
  actor_rollout_ref.rollout.agent.num_workers=4 actor_rollout_ref.rollout.agent.default_agent_loop=s3_team \
  actor_rollout_ref.rollout.agent.agent_loop_config_path=$V/agent_loops.yaml \
  trainer.logger='["console"]' trainer.project_name=s3verl trainer.experiment_name=${EXP:-coord_min} \
  trainer.n_gpus_per_node=$TRAIN_GPUS trainer.nnodes=1 trainer.val_before_train=${VAL_BEFORE:-True} trainer.test_freq=${TEST_FREQ:-10} \
  trainer.total_training_steps=${STEPS:-20} trainer.total_epochs=1 trainer.save_freq=${SAVE_FREQ:-20} \
  trainer.default_local_dir=$OUT/ckpt trainer.resume_mode=${RESUME:-disable} ${RESUME_PATH:+trainer.resume_from_path=$RESUME_PATH} trainer.max_actor_ckpt_to_keep=1 \
  ray_kwargs.ray_init.num_cpus=${RAY_CPUS:-64} $MODE_ARGS $OS_ARGS $EXTRA 2>&1 | tee -a $OUT/train.log
