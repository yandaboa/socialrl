#!/bin/bash
# On a shared machine: continue finished 200-step runs to STEPS (default 400) one after the other, each on all 8 GPUs, in the layout of
# s3m_poly_h2q4 (Dec 23). Every run continues in a NEW directory ckpt/<NEW>, from hard links to the old run's resume state (weights,
# optimizer, step), so the old run's files are not touched. Reward, data order, seed and schedule are those of the old run.
# A run starts only when all 8 GPUs have shown under 1 GB for STABLE (default 10) checks one minute apart, and MIN_GB of disk are free.
# Usage: nohup bash gpu_extend.sh "OLD NEW" ["OLD NEW" ...] > ROOT/logs/gpu_extend.log 2>&1 &     PREP=1: only make the directories
#        touch ROOT/logs/gpu_extend.STOP to cancel what has not started yet
H=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); W=$(cd $H/../.. && pwd); T=${STEPS:-400}; STOPF=$W/logs/gpu_extend.STOP
say() { echo "$(date -u '+%m-%d %T')" "$@"; }
prep() {
  local a=$W/ckpt/$1 b=$W/ckpt/$2 r n; [ -f $b/run.env ] && { say "$2: directory exists, kept"; return 0; }
  r=$(ls -d $a/ckpt/resume_step_* | grep -v '\.tmp$' | sort -t_ -k3 -V | tail -1); n=${r##*_}; [ -f $r/opt.safetensors ] || { say "no resume state in $a"; return 1; }
  mkdir -p $b/ckpt $b/io && cp -r $a/data $b/data && cp -rl $r $b/ckpt/ || return 1
  ( set -a; . $a/run.env; cat <<EOT
MODEL=$W/ckpt/sft_r1/update_45_mtp ARM=$ARM OBJECTIVE=$OBJECTIVE DIV_COUNT=$DIV_COUNT JUDGE=1 SCHEDULE=$SCHEDULE STEPS=$T PROMPTS=$PROMPTS MINI=$MINI
OVERSAMPLE=$OVERSAMPLE FILTER_METRIC=$FILTER_METRIC SEED=$SEED SAVE_FREQ=20 RESUME_FREQ=10 TEST_FREQ=$TEST_FREQ VAL_COUNT=$VAL_COUNT
EOT
  sed -n '3,$p' $W/ckpt/s3m_poly_h2q4/run.env ) > $b/run.env
  say "$2: prepared from $1 at step $n"
}
for q in "$@"; do set -- $q; prep $1 $2 || exit 1; done_list="$done_list $2"; done
[ "${PREP:-0}" = 1 ] && exit 0
for run in $done_list; do
  say "$run: waiting for 8 idle GPUs"; ok=0
  while [ $ok -lt ${STABLE:-10} ]; do
    [ -f $STOPF ] && { say "STOP file: leaving"; exit 0; }
    n=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '$1 < 1000' | wc -l); [ "$n" = 8 ] && ok=$((ok + 1)) || ok=0; sleep 60
  done
  g=$(df -BG --output=avail $W | tail -1 | tr -dc 0-9); [ $g -ge ${MIN_GB:-190} ] || { say "$run: only $g GB of disk free, not started"; exit 1; }
  RUN=$run bash $H/run_rl_gpu.sh > $W/logs/run_rl_$run.log 2>&1; say "$run: launcher exit $?: $(tail -1 $W/logs/run_rl_$run.log)"
  RUN=$run STALL=25 bash $H/ops/gpu_watchdog.sh > $W/logs/watchdog_$run.log 2>&1 || { say "$run: watchdog gave up"; bash $H/ops/gpu_stop.sh $run; exit 1; }
  say "$run: finished"
done
say "all done"
