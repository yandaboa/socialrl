#!/bin/bash
# Judge-free MARL baselines (Nov 17 2026). Usage: ARM=any|any_len [SEED=n] bash start_marl.sh
# SEED sets the training-data order (data.seed); rollout sampling is unseeded anyway. SEED=1 is the original run (dir marl_<arm>).
#   any      team reward 1 if any member's final answer is correct, else 0
#   any_len  s^3 paper (arXiv 2611.08615) reward: any x (1 - 0.25 x min(1, team tokens / (4 x 7168)))
# Both: the paper's advantage (team reward standardised over the 8 teams of a problem, every member token gets it),
# Qwen3.5-4B-Base, 16 problems x 8 teams x 4 agents, opening round + free messaging (128-token chunks), "who" prompt,
# the same optimiser settings as the s3v2_who run. No clustering judge; every eval transcript is saved for offline judging.
ARM=${ARM:?ARM=any|any_len}; SEED=${SEED:-1}; R=marl_$ARM; [ $SEED != 1 ] && R=${R}_s$SEED; O=/workspace/ckpt/$R; mkdir -p $O
B=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/* | head -1)
[ -d $O/data ] || cp -r /workspace/ckpt/s3v2_who/data $O/       # same problem set / val split as the v2 run
cat > $O/run.env <<EOT
# $R: team reward TEAM_SCORE=$ARM, team_grpo advantage, no judge
export MODEL_PATH=$B PROMPT=who OPENING=1 PIECE=128 TEAM_SCORE=$ARM OBJECTIVE=team_grpo JUDGE=0 SAVE_ALL_VAL=1 LEN_LAMBDA=0.25 \\
  EXP=$R STEPS=400 PROMPTS=16 MINI=8 DATA_SEED=$SEED
EOT
# pods with a small /dev/shm (q38-judge: 8 GB) cannot hold the four 4 GB weight buckets (one per rank) next to vLLM's shm queues
[ $(df -BG --output=size /dev/shm | tail -1 | tr -dc 0-9) -lt 32 ] && echo "export VERL_SHM_DIR=/workspace/verl_shm   # small /dev/shm: file-backed weight buckets (patch 12)" >> $O/run.env
cd /workspace/s3verl; RUN=$R bash launch_run.sh
RUN=$R FINAL=400 setsid nohup bash watchdog_run.sh > $O/watchdog.log 2>&1 < /dev/null &
sleep 1; echo started $R
