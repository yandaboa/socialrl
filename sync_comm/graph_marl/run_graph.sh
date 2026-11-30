#!/bin/bash
# Maze MARL on verl 0.9.1: FSDP actor + vLLM rollout, colocated on NGPU GPUs, sync trainer (rollout and update alternate).
# One training step = PROMPTS mazes x TEAMS_PER teams x TEAM_N agents (default 16 x 8 x 4 = 512 episodes), MINI mazes per gradient step.
#   EXP        A (vanilla exploration) | B (math-gated)          SETTING   sparse | medium | dense | full  (training exit density 1/9, 3/9, 6/9, 9/9)
#   OBJECTIVE  ind | team | poly | div                           LAMBDA    weight of successful coverage in div (0.5)
#   STRATEGY   terminal | branch | family (what counts as a distinct strategy; default terminal for A, family for B)
#   THINK=1    Qwen3 thinking mode (default 0: tool call straight away)      COMM=1  message / read_messages tools
#   ACTOR_MAX_TOK / LOGP_MAX_TOK: tokens per forward batch (logits are tokens x 152k vocab: 16k tokens = 10 GB in fp32)
#   ROLLOUT_ATTN: vLLM attention backend override. Leave it unset: with ROCM_AITER_UNIFIED_ATTN (the Qwen3.5 runs' setting) Qwen3-1.7B returned
#     garbage turns once ~250+ agents were generating at once (Nov 30 diagnostics: clean at 128 agents, clean with the default backend at any load).
#   TEMP: sampling temperature of TRAINING rollouts (1.0; evals always sample at 1.0). ENTROPY: entropy bonus coefficient (0).
#   NGPU (4), GPUS (e.g. "2" to pin a 1-GPU run to GPU 2), LR (1e-6), STEPS, TEST_FREQ (10), SAVE_FREQ (20), N_VAL mazes per eval split (64), DATA_SEED
S=/workspace/sync_comm; G=$S/graph_marl; OUT=${OUT:?set OUT}; mkdir -p $OUT/teams
source /workspace/s3verl/venv/bin/activate
export HF_HOME=/workspace/hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH=$G:$S/verl_s3 GRAPH_LOG_DIR=$OUT/teams
export VERL_FORCE_SHM=1 VERL_DROP_TIED_LMHEAD=1 RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES=1 VLLM_ROCM_USE_AITER=1 VERL_PIN_SHM=${PIN_SHM:-0}
EXP=${EXP:-A}; SETTING=${SETTING:-full}; NGPU=${NGPU:-4}
# GPUS pins the run to specific GPUs (several runs can share a pod). Ray then hands each actor its GPU through *_VISIBLE_DEVICES, so the
# "noset" mode (verl calls set_device(physical id), which is out of range when only some GPUs are visible) must be off.
[ -n "${GPUS:-}" ] && { export HIP_VISIBLE_DEVICES=$GPUS; unset RAY_EXPERIMENTAL_NOSET_HIP_VISIBLE_DEVICES CUDA_VISIBLE_DEVICES; }
PROMPTS=${PROMPTS:-16}; MINI=${MINI:-8}; TEAM_N=${TEAM_N:-4}; TEAMS_PER=${TEAMS_PER:-8}; N_VAL=${N_VAL:-64}
export GRAPH_PARSE=${PARSE:-lenient}      # tool-call parser: lenient | strict (see harness.parse_action)
export GRAPH_LOGPROBS=${LOGPROBS:-1} GRAPH_MAX_INFLIGHT=${MAX_INFLIGHT:-0}
export GRAPH_TEAM_N=$TEAM_N GRAPH_TEAMS_PER=$TEAMS_PER GRAPH_OBJECTIVE=${OBJECTIVE:-team} GRAPH_LAMBDA=${LAMBDA:-0.5} GRAPH_POLY_D=${POLY_D:-terminal} \
       GRAPH_STRATEGY=${STRATEGY:-$([ $EXP = B ] && echo family || echo terminal)} GRAPH_THINK=${THINK:-0} GRAPH_COMM=${COMM:-0}
# response cap = generated + tool-result tokens after the first prompt; the harness stops an agent before it (nothing is truncated)
RESP_CAP=${RESP_CAP:-$([ $EXP = B ] || [ "${THINK:-0}" = 1 ] && echo 6144 || echo 2560)}
MODEL=${MODEL_PATH:-$(ls -d $HF_HOME/hub/models--Qwen--Qwen3-1.7B/snapshots/* | head -1)}
[ -f $OUT/data/val.parquet ] || python3 $G/prep_graph_data.py $OUT/data --exp $EXP --setting $SETTING --n-val $N_VAL --seed0 $(( ${DATA_SEED:-1} * 1000000 )) $([ "${THINK:-0}" = 1 ] && echo --think) ${MATH_PARAMS:+--math-params "$MATH_PARAMS"} || exit 1
NVAL=$(python3 -c "import json;print(json.load(open('$OUT/data/meta.json'))['n_val'])")
echo "EXP=$EXP SETTING=$SETTING OBJECTIVE=$GRAPH_OBJECTIVE lambda=$GRAPH_LAMBDA strategy=$GRAPH_STRATEGY think=$GRAPH_THINK comm=$GRAPH_COMM | $PROMPTS mazes x $TEAMS_PER teams x $TEAM_N agents, mini=$MINI, ngpu=$NGPU gpus=${GPUS:-all}, lr=${LR:-1e-6}, cap=$RESP_CAP, val mazes=$NVAL"
cd $OUT
python3 -m verl.trainer.main_ppo \
  algorithm.adv_estimator=grpo algorithm.norm_adv_by_std_in_grpo=False algorithm.use_kl_in_reward=False \
  data.train_files=$OUT/data/train.parquet data.val_files=$OUT/data/val.parquet \
  data.train_batch_size=$PROMPTS data.val_batch_size=$NVAL data.max_prompt_length=1024 data.max_response_length=$RESP_CAP \
  data.filter_overlong_prompts=False data.truncation=error data.shuffle=True data.seed=${DATA_SEED:-1} data.dataloader_num_workers=2 \
  actor_rollout_ref.model.path=$MODEL actor_rollout_ref.model.use_remove_padding=${REMOVE_PAD:-False} actor_rollout_ref.model.enable_gradient_checkpointing=${GRAD_CKPT:-False} \
  actor_rollout_ref.model.use_fused_kernels=False \
  actor_rollout_ref.actor.optim.lr=${LR:-1e-6} actor_rollout_ref.actor.optim.weight_decay=0.01 \
  actor_rollout_ref.actor.ppo_mini_batch_size=$MINI actor_rollout_ref.actor.use_dynamic_bsz=True \
  actor_rollout_ref.actor.ppo_max_token_len_per_gpu=${ACTOR_MAX_TOK:-16384} \
  actor_rollout_ref.actor.clip_ratio_low=0.2 actor_rollout_ref.actor.clip_ratio_high=0.28 actor_rollout_ref.actor.clip_ratio_c=3.0 \
  actor_rollout_ref.actor.grad_clip=${GRAD_CLIP:-0.3} actor_rollout_ref.actor.ppo_epochs=1 \
  actor_rollout_ref.actor.loss_agg_mode=seq-mean-token-mean \
  actor_rollout_ref.actor.use_kl_loss=False actor_rollout_ref.actor.entropy_coeff=${ENTROPY:-0} actor_rollout_ref.actor.use_torch_compile=False \
  actor_rollout_ref.actor.fsdp_config.param_offload=False actor_rollout_ref.actor.fsdp_config.optimizer_offload=False \
  actor_rollout_ref.rollout.name=vllm actor_rollout_ref.rollout.mode=async actor_rollout_ref.rollout.tensor_model_parallel_size=1 \
  actor_rollout_ref.rollout.gpu_memory_utilization=${GPU_UTIL:-0.35} actor_rollout_ref.rollout.max_model_len=8192 \
  actor_rollout_ref.rollout.max_num_seqs=${MAX_SEQS:-512} actor_rollout_ref.rollout.max_num_batched_tokens=${MAXBATCH:-16384} \
  actor_rollout_ref.rollout.enforce_eager=False actor_rollout_ref.rollout.free_cache_engine=False \
  ${ROLLOUT_ATTN:++actor_rollout_ref.rollout.engine_kwargs.vllm.attention_backend=$ROLLOUT_ATTN} \
  actor_rollout_ref.rollout.load_format=auto actor_rollout_ref.rollout.disable_log_stats=False actor_rollout_ref.rollout.skip_tokenizer_init=False \
  actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=2048 actor_rollout_ref.rollout.calculate_log_probs=True actor_rollout_ref.rollout.n=$((TEAM_N * TEAMS_PER)) \
  actor_rollout_ref.rollout.log_prob_use_dynamic_bsz=True actor_rollout_ref.rollout.log_prob_max_token_len_per_gpu=${LOGP_MAX_TOK:-16384} \
  actor_rollout_ref.rollout.temperature=${TEMP:-1.0} \
  actor_rollout_ref.rollout.val_kwargs.n=$TEAM_N actor_rollout_ref.rollout.val_kwargs.do_sample=True \
  actor_rollout_ref.rollout.val_kwargs.temperature=1.0 actor_rollout_ref.rollout.val_kwargs.top_p=1.0 \
  actor_rollout_ref.rollout.agent.num_workers=${AGENT_WORKERS:-4} actor_rollout_ref.rollout.agent.default_agent_loop=graph_team \
  actor_rollout_ref.rollout.agent.agent_loop_config_path=$G/agent_loops.yaml \
  trainer.logger='["console"]' trainer.project_name=graph_marl trainer.experiment_name=${RUN:-graph} \
  trainer.n_gpus_per_node=$NGPU trainer.nnodes=1 trainer.val_before_train=${VAL_BEFORE:-True} trainer.test_freq=${TEST_FREQ:-10} \
  trainer.total_training_steps=${STEPS:-100} trainer.total_epochs=1 trainer.save_freq=${SAVE_FREQ:-20} \
  trainer.default_local_dir=$OUT/ckpt trainer.resume_mode=${RESUME:-disable} trainer.max_actor_ckpt_to_keep=1 \
  ray_kwargs.ray_init.num_cpus=${RAY_CPUS:-48} trainer.v1.trainer_mode=sync $EXTRA 2>&1 | tee -a $OUT/train.log
