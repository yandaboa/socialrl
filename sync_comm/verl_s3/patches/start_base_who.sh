#!/bin/bash
# RL from Qwen3.5-4B-Base with the merged protocol and the "work out who uses which approach" prompt
R=s3base_who; O=/workspace/ckpt/$R; mkdir -p $O
B=$(ls -d /workspace/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/* | head -1)
cat > $O/run.env <<EOT
# opening round + free messaging, 128-token chunks, team-strategy prompt "who"; team-level set-score reward with leave-one-out baseline
export MODEL_PATH=$B PROMPT=who OPENING=1 PIECE=128 TEAM_SCORE=set EXP=base_who STEPS=400
EOT
for p in $(pgrep -f "EngineCore"); do kill -9 $p 2>/dev/null; done; sleep 3
cd /workspace/s3verl; RUN=$R bash launch_run.sh
RUN=$R FINAL=400 setsid nohup bash watchdog_run.sh > $O/watchdog.log 2>&1 < /dev/null &
sleep 1; echo started; cat $O/run.env | tail -1
