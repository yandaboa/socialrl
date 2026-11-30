#!/bin/bash
# Difficulty calibration for the math-gated maze (EXPERIMENT_SPEC.md section 4): measure the pretrained model's forced-branch path
# completion rate for each family over a grid of operand ranges, to pick ranges that land in the targets
# (easy 70-90%, medium 30-60%, hard 10-30%). Needs a vLLM server for the model (serve_base.sh). Usage: math_calibrate.sh MODEL_DIR [N]
M=${1:?model dir}; N=${2:-48}; cd "$(dirname "$(readlink -f "$0")")"
run() {   # family, json params
  r=$(python3 eval_standalone.py B --model-path $M --n $N --splits force_$1 --math-params "{\"$1\": $2}" 2>/dev/null | grep "^| force_$1 " | head -1)
  echo "| $1 | $2 | $(echo "$r" | cut -d'|' -f4 | tr -d ' ') | $(echo "$r" | cut -d'|' -f8 | tr -d ' ') |"
}
echo "| family | operand ranges | path completion (agent success) | reached a terminal |"; echo "|---|---|---|---|"
for p in '{"lo": 10, "hi": 99}' '{"lo": 100, "hi": 999}' '{"lo": 1000, "hi": 9999}' '{"lo": 10000, "hi": 99999}'; do run add "$p"; done
for p in '{"lo": 2, "hi": 12}' '{"lo": 6, "hi": 30}' '{"lo": 11, "hi": 99}' '{"lo": 101, "hi": 299}'; do run mul "$p"; done
for p in '{"lo": 2, "hi": 20, "mlo": 3, "mhi": 9}' '{"lo": 11, "hi": 40, "mlo": 3, "mhi": 9}' '{"lo": 11, "hi": 99, "mlo": 7, "mhi": 13}' '{"lo": 100, "hi": 299, "mlo": 14, "mhi": 23}'; do run mod "$p"; done
