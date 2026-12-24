#!/bin/bash
# On a shared machine: start queued runs as GPUs become free. A GPU counts as free once it has shown under 1 GB in use for STABLE
# (default 5) checks one minute apart, so a pause between two stages of somebody else's job is not taken for the end of it. Each run
# takes the 4 lowest-numbered free GPUs: two for training (each also runs a small policy server), one policy server, one policy
# server + judge (the layout measured on H200, see README), then gets its watchdog. The queue ends when every run was started.
# Usage: nohup bash gpu_queue.sh "RUN ARM PORT0 [NAME=VALUE ...]" ["RUN ARM PORT0 ..."] > ROOT/logs/gpu_queue.log 2>&1 &      DRY=1: only print
H=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); W=$(cd $H/../.. && pwd); mkdir -p $W/logs
C="STEPS=200 PROMPTS=8 MINI=4 OVERSAMPLE=16 SEED=1 JUDGE=1 HELDOUT=all TEST_FREQ=20 SAVE_FREQ=10 JUDGE_UTIL=0.27 POLICY_UTILS=0.85,0.58,0.33,0.33 POLICY_WEIGHTS=3,2,1,1"
declare -A ok; taken=" "; q=("$@")
echo "$(date -u '+%m-%d %T') queue of ${#q[@]} runs, waiting for 4 free GPUs each"
while [ ${#q[@]} -gt 0 ]; do
  free=()
  while IFS=', ' read -r i m; do
    case "$taken" in *" $i "*) continue ;; esac
    if [ "$m" -lt 1000 ]; then ok[$i]=$(( ${ok[$i]:-0} + 1 )); else ok[$i]=0; fi
    [ ${ok[$i]} -ge ${STABLE:-5} ] && free+=($i)
  done < <(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits)
  if [ ${#free[@]} -ge 4 ]; then
    set -- ${q[0]}; run=$1; arm=$2; port=$3; shift 3; q=("${q[@]:1}"); a=${free[0]}; b=${free[1]}; c=${free[2]}; d=${free[3]}; taken="$taken$a $b $c $d "
    echo "$(date -u '+%m-%d %T') $run ($arm) on GPUs $a,$b (training + small servers), $c (server), $d (server + judge), ports from $port"
    [ "${DRY:-0}" = 1 ] && continue
    env $C "$@" RUN=$run ARM=$arm PORT0=$port TRAIN_GPUS=$a,$b POLICY_GPUS=$c,$d,$a,$b JUDGE_GPU=$d bash $H/run_rl_gpu.sh > $W/logs/run_rl_$run.log 2>&1
    echo "$(date -u '+%m-%d %T') launcher exit $?: $(tail -1 $W/logs/run_rl_$run.log)"
    RUN=$run setsid nohup bash $H/ops/gpu_watchdog.sh > $W/logs/watchdog_$run.log 2>&1 < /dev/null &
    continue
  fi
  sleep 60
done
echo "$(date -u '+%m-%d %T') queue empty"
