#!/bin/bash
# Base-model RL, 512 agents/step, merged protocol + "who" prompt, remote Qwen3.8-27B judge (strict v2 rules, full-length view)
R=s3v2_who; O=/workspace/ckpt/$R; mkdir -p $O
B=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/* | head -1)
cat > $O/run.env <<EOT
# 16 problems x 8 teams x 4 agents; opening round + free messaging, 128-token chunks, "who" prompt; team set score, leave-one-out baseline;
# judge: yanda-q38-judge endpoint (Qwen3.8-27B PTPC FP8), strict v2 team rules, full generations; adoption tracked, not filtered
. /workspace/s3verl/judge_key.env
export MODEL_PATH=$B PROMPT=who OPENING=1 PIECE=128 TEAM_SCORE=set EXP=v2_who STEPS=400 PROMPTS=16 MINI=8 \\
  JUDGE_STRICT=2 JUDGE_MAX_CHARS=0 JUDGE_CONCURRENCY=128 REMOTE_JUDGE_URL=https://yanda-q38-judge-mwiuhms7.run.openrelay.inc/v1
EOT
cd /workspace/s3verl; RUN=$R bash launch_run.sh
RUN=$R FINAL=400 setsid nohup bash watchdog_run.sh > $O/watchdog.log 2>&1 < /dev/null &
sleep 1; echo started
