#!/bin/bash
# LOCAL: copy SFT checkpoints (default: the final update of the team, solo and first-door-tie-break runs) to sync_comm/results/s3_explore_models/. Usage: H=mi355x-s3x pull_models.sh [social/update_50 ...]
H=${H:-mi355x-s3x}; D=/home/yandabao/socialrl/sync_comm/results/s3_explore_models; mkdir -p $D
for m in ${@:-social/update_50 solo/update_50 social_first/update_50}; do
  mkdir -p $D/$m; timeout 3000 ssh -o ConnectTimeout=30 $H "cd /workspace/s3x/runs/$m && tar c ." | tar x -C $D/$m && echo "$(date +%H:%M) $m $(du -sh $D/$m | cut -f1)" || echo "FAILED $m"
done
