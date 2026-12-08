#!/bin/bash
# RL on the s3 exploration task from an SFT checkpoint, on verl 0.9.1: FSDP actor + vLLM rollout colocated on NGPU GPUs, sync trainer.
# One training step = PROMPTS trees x TEAMS_PER teams x TEAM_N explorers (default 16 x 8 x 4 = 512 histories), MINI trees per gradient step.
#   MODEL_PATH  the SFT checkpoint (HF directory)      EXITS      training exit density: all | 6 | 3 | 1 (of 9 dead ends at depth 2)
#   OBJECTIVE   team | mean | poly | div (all with the s3 token cost, TOKEN_COST=0.25)        LAMBDA 0.5        STRATEGY terminal | family        DIVERSITY legacy | leaves | strategies (one count for both poly and div)
#   ALLOWANCE   generated tokens per explorer (2500: enough to search one first-level branch of a depth-2 tree)
#   RESP_CAP    tokens after the first prompt per history (generated + tool outputs)
#   GPUS (pin to one GPU, e.g. "0", with NGPU=1), LR, STEPS, TEST_FREQ, SAVE_FREQ, N_VAL trees per in-training eval split, DATA_SEED
S=/workspace/sync_comm; G=$S/s3_explore; OUT=${OUT:?set OUT}; mkdir -p $OUT/teams
source /workspace/s3verl/venv/bin/activate
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH=$G:$S/verl_s3 S3X_LOG_DIR=$OUT/teams
export VERL_FORCE_SHM=1 VERL_DROP_TIED_LMHEAD=1 RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES=1 VLLM_ROCM_USE_AITER=1 VERL_PIN_SHM=${PIN_SHM:-0}
NGPU=${NGPU:-1}
[ -n "${GPUS:-}" ] && { export HIP_VISIBLE_DEVICES=$GPUS; unset RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES CUDA_VISIBLE_DEVICES; }
PROMPTS=${PROMPTS:-16}; MINI=${MINI:-8}; TEAM_N=${TEAM_N:-4}; TEAMS_PER=${TEAMS_PER:-8}; N_VAL=${N_VAL:-24}; EXITS=${EXITS:-all}
export S3X_TEAM_N=$TEAM_N S3X_TEAMS_PER=$TEAMS_PER S3X_OBJECTIVE=${OBJECTIVE:-team} S3X_LAMBDA=${LAMBDA:-0.5} S3X_TOKEN_COST=${TOKEN_COST:-0.25} \
       S3X_STRATEGY=${STRATEGY:-terminal} S3X_DIVERSITY=${DIVERSITY:-legacy} S3X_ALLOWANCE=${ALLOWANCE:-2500}
RESP_CAP=${RESP_CAP:-8192}
MODEL=${MODEL_PATH:?set MODEL_PATH to the SFT checkpoint}
[ -f $OUT/data/val.parquet ] || (cd $G && python3 rl_prep_data.py $OUT/data --exits $EXITS --n-val $N_VAL --seed0 $(( ${DATA_SEED:-1} * 1000000 )) ${SPEC_EXTRA_FILE:+--extra "$(cat $SPEC_EXTRA_FILE)"}) || exit 1
NVAL=$(python3 -c "import json;print(json.load(open('$OUT/data/meta.json'))['n_val'])")
echo "MODEL=$MODEL EXITS=$EXITS OBJECTIVE=$S3X_OBJECTIVE lambda=$S3X_LAMBDA cost=$S3X_TOKEN_COST strategy=$S3X_STRATEGY diversity=$S3X_DIVERSITY allowance=$S3X_ALLOWANCE | $PROMPTS trees x $TEAMS_PER teams x $TEAM_N, mini=$MINI, gpus=${GPUS:-all}, lr=${LR:-2e-6}, cap=$RESP_CAP, val rows=$NVAL"
cd $OUT
python3 -m verl.trainer.main_ppo \
  algorithm.adv_estimator=grpo algorithm.norm_adv_by_std_in_grpo=False algorithm.use_kl_in_reward=False \
  data.train_files=$OUT/data/train.parquet data.val_files=$OUT/data/val.parquet \
  data.train_batch_size=$PROMPTS data.val_batch_size=$NVAL data.max_prompt_length=2048 data.max_response_length=$RESP_CAP \
  data.filter_overlong_prompts=False data.truncation=error data.shuffle=True data.seed=${DATA_SEED:-1} data.dataloader_num_workers=2 \
  actor_rollout_ref.model.path=$MODEL actor_rollout_ref.model.use_remove_padding=${REMOVE_PAD:-False} actor_rollout_ref.model.enable_gradient_checkpointing=${GRAD_CKPT:-False} \
  actor_rollout_ref.model.use_fused_kernels=False \
  actor_rollout_ref.actor.optim.lr=${LR:-2e-6} actor_rollout_ref.actor.optim.weight_decay=0.01 \
  actor_rollout_ref.actor.ppo_mini_batch_size=$MINI actor_rollout_ref.actor.use_dynamic_bsz=True \
  actor_rollout_ref.actor.ppo_max_token_len_per_gpu=${ACTOR_MAX_TOK:-16384} \
  actor_rollout_ref.actor.clip_ratio_low=0.2 actor_rollout_ref.actor.clip_ratio_high=0.28 actor_rollout_ref.actor.clip_ratio_c=3.0 \
  actor_rollout_ref.actor.grad_clip=${GRAD_CLIP:-0.3} actor_rollout_ref.actor.ppo_epochs=1 \
  actor_rollout_ref.actor.loss_agg_mode=seq-mean-token-mean \
  actor_rollout_ref.actor.use_kl_loss=False actor_rollout_ref.actor.entropy_coeff=${ENTROPY:-0} actor_rollout_ref.actor.use_torch_compile=False \
  actor_rollout_ref.actor.fsdp_config.param_offload=False actor_rollout_ref.actor.fsdp_config.optimizer_offload=False \
  actor_rollout_ref.rollout.name=vllm actor_rollout_ref.rollout.mode=async actor_rollout_ref.rollout.tensor_model_parallel_size=1 \
  actor_rollout_ref.rollout.gpu_memory_utilization=${GPU_UTIL:-0.35} actor_rollout_ref.rollout.max_model_len=$((RESP_CAP + 2048)) \
  actor_rollout_ref.rollout.max_num_seqs=${MAX_SEQS:-512} actor_rollout_ref.rollout.max_num_batched_tokens=${MAXBATCH:-16384} \
  actor_rollout_ref.rollout.enforce_eager=False actor_rollout_ref.rollout.free_cache_engine=False \
  actor_rollout_ref.rollout.load_format=auto actor_rollout_ref.rollout.disable_log_stats=False actor_rollout_ref.rollout.skip_tokenizer_init=False \
  actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=2048 actor_rollout_ref.rollout.calculate_log_probs=True actor_rollout_ref.rollout.n=$((TEAM_N * TEAMS_PER)) \
  actor_rollout_ref.rollout.log_prob_use_dynamic_bsz=True actor_rollout_ref.rollout.log_prob_max_token_len_per_gpu=${LOGP_MAX_TOK:-16384} \
  actor_rollout_ref.rollout.temperature=${TEMP:-1.0} \
  actor_rollout_ref.rollout.val_kwargs.n=$TEAM_N actor_rollout_ref.rollout.val_kwargs.do_sample=True \
  actor_rollout_ref.rollout.val_kwargs.temperature=1.0 actor_rollout_ref.rollout.val_kwargs.top_p=1.0 \
  actor_rollout_ref.rollout.agent.num_workers=${AGENT_WORKERS:-4} actor_rollout_ref.rollout.agent.default_agent_loop=s3x_team \
  actor_rollout_ref.rollout.agent.agent_loop_config_path=$G/rl_agent_loops.yaml \
  trainer.logger='["console"]' trainer.project_name=s3x_rl trainer.experiment_name=${RUN:-s3x} \
  trainer.n_gpus_per_node=$NGPU trainer.nnodes=1 trainer.val_before_train=${VAL_BEFORE:-True} trainer.test_freq=${TEST_FREQ:-10} \
  trainer.total_training_steps=${STEPS:-100} trainer.total_epochs=1 trainer.save_freq=${SAVE_FREQ:-25} \
  trainer.default_local_dir=$OUT/ckpt trainer.resume_mode=${RESUME:-disable} trainer.max_actor_ckpt_to_keep=1 \
  ray_kwargs.ray_init.num_cpus=${RAY_CPUS:-40} trainer.v1.trainer_mode=sync $EXTRA 2>&1 | tee -a $OUT/train.log
