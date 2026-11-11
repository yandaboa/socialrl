#!/bin/bash
# Push the local Poly-EPO checkout to the node's training copy (/root/work/polyepo_fast).
# Usage: ./sync_to_node.sh            # sync
#        ./sync_to_node.sh --dry-run  # show what would change
# Never deletes files on the node; build artifacts and git metadata are not copied.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)/polyepo/"
DST="test2-mvtal2nx@ssh.run.openrelay.inc:/root/work/polyepo_fast/"
rsync -av --checksum "$@" \
  --exclude .git/ --exclude __pycache__/ --exclude '*.pyc' --exclude '*.egg-info/' --exclude outputs/ \
  "$SRC" "$DST"
