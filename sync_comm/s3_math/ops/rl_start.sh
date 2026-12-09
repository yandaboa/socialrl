#!/bin/bash
# On the pod: start (or resume) a math RL run from an SFT checkpoint with the verl_s3 stack (run after ops/rl_setup.sh).
# Several runs can share a pod on disjoint GPUs (own Ray directory and weight-sync socket per run).
# Usage: RUN=name MODEL=/workspace/ckpt/sft_r1/update_45 ARM=any_len|acc_len|poly_len|div_len GPUS=0,1 [SEED=1 STEPS=200 PROMPTS=8 MINI=4 PLAT=cuda|rocm] ops/rl_start.sh
#   any_len   normal MARL, the s^3 reward: any-correct x length discount (no judge)
#   acc_len   average success rate of the team's members x the same discount (no judge)
#   poly_len  mean correctness x distinct approaches / n x the same discount (judge)
#   div_len   (half any-correct + half that count / n) x the same discount (judge)
#   solo_len  single-agent baseline (Dr. GRPO with OBJECTIVE=team_mean): no message board, 32 independent samples per problem instead of
#             8 teams x 4, each sample scored on its own answer x its own length discount, advantage = score minus the mean of the 32.
#             Same number of trajectories per step as the team arms. MODEL is normally the base model (math/base). No judge.
# DIV_COUNT=all (default, the Poly-EPO count): approaches of all solutions, right or wrong, except the judge's degenerate cluster;
#   DIV_COUNT=correct: approaches of the correct solutions only (every run up to Dec 8).
# OBJECTIVE=team_mean (default, as Poly-EPO and Dr. GRPO): a team's advantage is its score minus the mean over the problem's 8 teams;
#   OBJECTIVE=team_grpo also divides by their standard deviation (every run up to Dec 8).
# All arms: plain prompt (protocol.py m_plain), no opening round, 128-token pieces, PROMPTS problems x 8 teams x 4.
# PLAT defaults to cuda when nvidia-smi exists, else rocm (MI355X). The two differ only in engine settings:
#   cuda  no speculative decoding, rollout engine 35% of the card (50% on a B200), 16k-token micro-batches for the update and the log-prob pass.
#         Keep 16k on any card: without flash-attn the trainer runs dense masked attention over the whole packed micro-batch, so
#         cost per token grows with its length (4x B300, same batch: update 301 s at 64k, 84-109 s at 16k). The judge (65k context,
#         about 30 GB): JUDGE_UTIL is set from the card size (0.12 on a 275 GB card, 0.18 on a 183 GB one); on a 96 GB card serve it on a spare GPU and pass REMOTE_JUDGE_URL
#   rocm  aiter unified attention, MTP drafts (the checkpoint needs the base model's mtp.* tensors: ops/graft_mtp.py),
#         rollout engine 45% of a 192 GB card, 64k-token micro-batches, one judge replica on each of the run's GPUs
# DIFFICULTY=1 trains on the problems of data/rl/train_difficulty_index.json that are inside its band (about 50% team success after SFT;
#   DIFFICULTY_LO / DIFFICULTY_HI override the band). The data are filtered once, on the first start.
# OVERSAMPLE=14 adds dynamic sampling: each step rolls out 14 problems, drops those where the arm's team score before the length
#   discount is the same for all 8 teams (FILTER_METRIC=own_score, default; any_correct = the Dec 8 filter), and trains on PROMPTS
#   of the rest (verl_s3/oversample_sampler.py; teams/oversample.jsonl logs what was dropped and kept). Use the same OVERSAMPLE for
#   every arm of a comparison: each arm then rolls out the same number of problems and trains on the same number.
# JUDGE=1 runs the approach judge in an arm whose reward does not use it (any_len, acc_len), so that every arm logs the same approach
#   count in training and evaluation and pays the same judge time; default: judge only for poly_len / div_len.
# HELDOUT=all adds all 300 held-out Polaris problems to the evaluation set (use VAL_BATCH=400); DIFFICULTY=1 alone adds the 96 of the band.
# PIN=0 (ROCm, a run that owns all GPUs of the pod): do not pin devices with GPUS; with GPUS set Ray gives every worker both
#   HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES and the rollout engine's model inspection aborts on the conflict (Dec 8).
# The settings of a run are written to its run.env on the first start; a restart reads them from there.
RUN=${RUN:?}; O=/workspace/ckpt/$RUN; mkdir -p $O/data
if [ ! -f $O/run.env ]; then
  MODEL=${MODEL:?}; ARM=${ARM:-any_len}; G=${GPUS:?}; N=$(echo $G | tr , '\n' | wc -l); J=1; case $ARM in any_len|acc_len) J=0;; esac; J=${JUDGE:-$J}
  TS=$ARM; SOLO=""; [ $ARM = solo_len ] && { TS=any_len; J=0; SOLO="NO_COMM=1 TEAM_N=1 TEAMS_PER=32"; }   # a "team" of one agent: its any-correct score is the agent's own
  PLAT=${PLAT:-$(command -v nvidia-smi > /dev/null && echo cuda || echo rocm)}
  if [ $PLAT = cuda ]; then DEV="CUDA_VISIBLE_DEVICES=$G"; D_MTP=False; D_ACT=16384; D_LOGP=16384
    # memory split from the card size (MiB): judge about 32 GB; rollout engine 35% of the card, or about 92 GB on cards over 150 GB
    # (B200 183 GB: 0.50 and 0.18; B300 275 GB: 0.35 and 0.12). The trainer itself peaked at 32 GB per card on B300.
    MEM=${CARD_MIB:-$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)}
    D_JU=$(awk -v m=$MEM 'BEGIN{j = 0.13; if (m > 150000) j = int(32000 / m * 100 + 0.999) / 100; printf "%.2f", j}')   # smaller cards: as before
    D_UTIL=$(awk -v m=$MEM 'BEGIN{u = 0.35; if (m > 150000 && 92000 / m > u) u = 92000 / m; printf "%.2f", u}')
  else DEV="GPUS=$G"; [ "${PIN:-1}" = 0 ] && DEV="PINNED=0"; D_MTP=True; D_UTIL=0.45; D_ACT=65536; D_LOGP=65536; D_JU=0.1; fi
  cp /workspace/sync_comm/s3_math/data/rl/*.parquet $O/data/
  if [ "${DIFFICULTY:-0}" = 1 ]; then   # keep only the problems in the difficulty band (difficulty_index.py); filters this run's copy
    python3 /workspace/sync_comm/s3_math/difficulty_index.py apply /workspace/sync_comm/s3_math/data/rl/train.parquet $O/data/train.parquet || exit 1
    python3 /workspace/sync_comm/s3_math/difficulty_index.py val /workspace/sync_comm/s3_math/data/rl/val.parquet $O/data/val.parquet || exit 1   # + held-out Polaris band problems
  fi
  if [ "${HELDOUT:-}" = all ]; then   # + all 300 held-out Polaris problems (their base counts are in the index: heldout_counts)
    HELDOUT=all python3 /workspace/sync_comm/s3_math/difficulty_index.py val /workspace/sync_comm/s3_math/data/rl/val.parquet $O/data/val.parquet || exit 1
  fi
  cat > $O/run.env <<EOT
export $DEV PLAT=$PLAT NGPU=$N MODEL_PATH=$MODEL PROMPT=m_plain OPENING=0 PIECE=128 TEAM_SCORE=$TS $SOLO OBJECTIVE=${OBJECTIVE:-team_mean} DIV_COUNT=${DIV_COUNT:-all} \\
  JUDGE=$J JUDGE_STRICT=2 JUDGE_GPUS="$(echo $G | tr , ' ')" JUDGE_UTIL=${JUDGE_UTIL:-$D_JU} JUDGE_MODEL=/workspace/models/judge ${REMOTE_JUDGE_URL:+REMOTE_JUDGE_URL=$REMOTE_JUDGE_URL} SAVE_ALL_VAL=1 LEN_LAMBDA=0.25 EXP=$RUN STEPS=${STEPS:-200} PROMPTS=${PROMPTS:-8} MINI=${MINI:-4} \\
  DATA_SEED=${SEED:-1} PIN_SHM=0 MTP=${MTP:-$D_MTP} GPU_UTIL=${GPU_UTIL:-$D_UTIL} ACTOR_MAX_TOK=${ACTOR_MAX_TOK:-$D_ACT} LOGP_MAX_TOK=${LOGP_MAX_TOK:-$D_LOGP} \\
  TEST_FREQ=${TEST_FREQ:-10} SAVE_FREQ=${SAVE_FREQ:-10} FREE_CACHE=False MODE=sync RAY_CPUS=${RAY_CPUS:-28} OVERSAMPLE=${OVERSAMPLE:-0} FILTER_METRIC=${FILTER_METRIC:-own_score} VAL_BATCH=${VAL_BATCH:-100}
EOT
fi
. $O/run.env
[ -n "${PINNED:-}" ] && unset GPUS      # PIN=0: never hand GPUS to run_verl_s3.sh, even when it is in the caller's environment
VB=True; RS=disable; [ -f $O/ckpt/latest_checkpointed_iteration.txt ] && { VB=False; RS=auto; }
export RAY_TMPDIR=/tmp/ray_$RUN VERL_ZMQ_TAG=-$RUN; mkdir -p $RAY_TMPDIR
cd /workspace/sync_comm/verl_s3 && OUT=$O RESUME=$RS VAL_BEFORE=${VAL_BEFORE:-$VB} setsid nohup ./run_verl_s3.sh > $O/launch_$(date -u +%m%d_%H%M%S).log 2>&1 < /dev/null &
sleep 1; echo "started $RUN (resume=$RS): tail -f $O/train.log"
