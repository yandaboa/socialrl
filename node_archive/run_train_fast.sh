#!/bin/bash
# Usage: ALGO=polyepo|grpo EXP=name [TOTAL_STEPS=N] [VAL_BEFORE=True] ./run_train.sh
source /root/work/env.sh
REPO=${REPO:-/root/work/polyepo_fast}; cd $REPO; export PYTHONPATH=$REPO
unset ROCR_VISIBLE_DEVICES CUDA_VISIBLE_DEVICES
if [ -n "$GPUS" ]; then export HIP_VISIBLE_DEVICES=$GPUS; else unset HIP_VISIBLE_DEVICES; fi
export RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES=1
export RAY_heartbeat_timeout_milliseconds=60000
export RAY_gcs_node_manager_max_heartbeat_misses=120
export VLLM_ROCM_USE_AITER=0
if [ "${ROLLOUT_AITER:-0}" = 1 ]; then source /root/work/aiter_build/aiter_env.sh; export VLLM_ROCM_USE_AITER=1; fi
export VERL_VLLM_SLEEP=0
export POLYEPO_STREAM_JUDGE=${POLYEPO_STREAM_JUDGE:-1}
export VERL_ROLLOUT_TIMELINE=${VERL_ROLLOUT_TIMELINE:-1}
# local judge (see run_judge.sh)
export JUDGE_BASE_URL=${JUDGE_BASE_URL:-http://127.0.0.1:8100/v1}
export JUDGE_MODEL=${JUDGE_MODEL:-judge}
export JUDGE_DISABLE_THINKING=1
export JUDGE_MAX_CONCURRENCY=${JUDGE_MAX_CONCURRENCY:-96}

ALGO=${ALGO:-polyepo}
EXP=${EXP:-$ALGO}
RAY_DIR=/tmp/ray_$EXP; mkdir -p $RAY_DIR
SAVE_FREQ=${SAVE_FREQ:--1}
MODEL_PATH=${MODEL_PATH:-Qwen/Qwen3-4B-Base}
TOTAL_STEPS=${TOTAL_STEPS:-100}
VAL_BEFORE=${VAL_BEFORE:-True}
TEST_FREQ=${TEST_FREQ:-50}
NGPUS=${NGPUS:-4}
ENFORCE_EAGER=${ENFORCE_EAGER:-True}
FULL_BATCH_SIZE=${FULL_BATCH_SIZE:-128}
PPO_MINI_BATCH_SIZE=${PPO_MINI_BATCH_SIZE:-64}
MICRO_BATCH_SIZE=1
ROLLOUT_N=${ROLLOUT_N:-8}
VAL_N=${VAL_N:-16}
RESP_LEN=${RESP_LEN:-4096}
D=/root/work/polyepo/data
TRAIN_DATASET_PATH=$D/polaris/train.parquet
TEST_DATASET_PATH=${TEST_DATASET_PATH:-"['$D/math_500/test.parquet','$D/aime25/test.parquet','$D/beyondaime/test.parquet','$D/minerva/test.parquet']"}
if [ "$ALGO" = "polyepo" ]; then CLIP_HIGH=0.28; else CLIP_HIGH=0.2; fi
CG_ARGS=""
if [ "$ENFORCE_EAGER" = "False" ]; then CG_ARGS="+actor_rollout_ref.rollout.engine_kwargs.vllm.compilation_config.level=0 +actor_rollout_ref.rollout.engine_kwargs.vllm.compilation_config.cudagraph_mode=FULL"; fi

python3 -m verl.trainer.main_ppo \
    algorithm.adv_estimator=$ALGO \
    data.train_files=$TRAIN_DATASET_PATH \
    data.val_files="$TEST_DATASET_PATH" \
    data.train_batch_size=$FULL_BATCH_SIZE \
    data.max_prompt_length=1024 \
    data.max_response_length=$RESP_LEN \
    data.filter_overlong_prompts=True \
    data.truncation='error' \
    actor_rollout_ref.model.path=$MODEL_PATH \
    actor_rollout_ref.actor.optim.lr=1e-6 \
    actor_rollout_ref.model.use_remove_padding=True \
    actor_rollout_ref.actor.ppo_mini_batch_size=$PPO_MINI_BATCH_SIZE \
    actor_rollout_ref.actor.ppo_micro_batch_size_per_gpu=$MICRO_BATCH_SIZE \
    actor_rollout_ref.actor.use_dynamic_bsz=${DYN_BSZ:-True} \
    actor_rollout_ref.actor.ppo_max_token_len_per_gpu=${ACTOR_MAX_TOK:-49152} \
    actor_rollout_ref.ref.log_prob_use_dynamic_bsz=${DYN_BSZ:-True} \
    actor_rollout_ref.ref.log_prob_max_token_len_per_gpu=${LOGP_MAX_TOK:-98304} \
    actor_rollout_ref.rollout.log_prob_use_dynamic_bsz=${DYN_BSZ:-True} \
    actor_rollout_ref.rollout.log_prob_max_token_len_per_gpu=${LOGP_MAX_TOK:-98304} \
    actor_rollout_ref.actor.use_kl_loss=False \
    actor_rollout_ref.actor.kl_loss_coef=0.0 \
    actor_rollout_ref.actor.clip_ratio_low=0.2 \
    actor_rollout_ref.actor.clip_ratio_high=$CLIP_HIGH \
    actor_rollout_ref.actor.grad_clip=0.3 \
    actor_rollout_ref.actor.ppo_epochs=1 \
    actor_rollout_ref.actor.loss_agg_mode="seq-mean-token-sum-norm" \
    actor_rollout_ref.model.enable_gradient_checkpointing=${GRAD_CKPT:-True} \
    actor_rollout_ref.actor.fsdp_config.param_offload=False \
    actor_rollout_ref.actor.fsdp_config.optimizer_offload=False \
    actor_rollout_ref.rollout.log_prob_micro_batch_size_per_gpu=$MICRO_BATCH_SIZE \
    actor_rollout_ref.rollout.tensor_model_parallel_size=1 \
    actor_rollout_ref.rollout.name=vllm \
    actor_rollout_ref.rollout.enforce_eager=$ENFORCE_EAGER \
    actor_rollout_ref.rollout.free_cache_engine=$ENFORCE_EAGER $CG_ARGS \
    actor_rollout_ref.rollout.max_num_batched_tokens=${MAX_BATCHED:-16384} \
    actor_rollout_ref.rollout.gpu_memory_utilization=${GPU_UTIL:-0.4} \
    actor_rollout_ref.rollout.n=$ROLLOUT_N \
    actor_rollout_ref.ref.log_prob_micro_batch_size_per_gpu=$MICRO_BATCH_SIZE \
    actor_rollout_ref.ref.fsdp_config.param_offload=True \
    actor_rollout_ref.rollout.val_kwargs.n=$VAL_N \
    actor_rollout_ref.rollout.val_kwargs.do_sample=True \
    actor_rollout_ref.rollout.val_kwargs.temperature=1.0 \
    actor_rollout_ref.rollout.multi_turn.enable=False \
    actor_rollout_ref.actor.entropy_coeff=0 \
    algorithm.use_kl_in_reward=False \
    algorithm.norm_adv_by_std_in_grpo=False \
    algorithm.kl_ctrl.kl_coef=0.0 \
    reward_model.reward_manager=multi_thread \
    +polyppo_clustering.cluster_prompt_file=/root/work/polyepo/verl/trainer/ppo/cluster_prompts.py \
    +polyppo_clustering.cluster_prompt_fn='math_cluster_fn' \
    trainer.logger='["console"]' \
    trainer.val_before_train=$VAL_BEFORE \
    trainer.val_on_last_step=True \
    trainer.project_name=verl_polyepo \
    trainer.experiment_name=$EXP \
    trainer.log_val_generations=1 \
    trainer.n_gpus_per_node=$NGPUS \
    trainer.nnodes=1 \
    trainer.save_freq=$SAVE_FREQ \
    trainer.max_actor_ckpt_to_keep=${MAX_CKPT_KEEP:-1} \
    trainer.test_freq=$TEST_FREQ \
    trainer.total_epochs=5 \
    trainer.total_training_steps=$TOTAL_STEPS \
    trainer.default_local_dir=/root/work/ckpt/$EXP \
    ray_init.num_cpus=${RAY_CPUS:-64} \
    ray_init.ray_dir=$RAY_DIR $EXTRA_ARGS 2>&1 | tee /root/work/logs/train_${EXP}.log
