#!/bin/bash
# On the TPU VM: bring up the policy server on one chip and measure it. Usage: probe_serve.sh PORT CHIP [TAG] ; results in ~/work/logs/serve_TAG.*
# PM=checkpoint dir serves that checkpoint instead of the base model; CONC, TEAMS=0, RELOADTEST=0, RESTART=0 trim the steps.
# Steps: cold start -> request features -> throughput by concurrency -> one training step's worth of real team rollouts
# -> weight reload (same weights, then perturbed) -> restart (warm start).
PORT=${1:?}; CHIP=${2:?}; TAG=${3:-$PORT}; W=$HOME/work; L=$W/logs; S=$W/sync_comm; P=$W/venv_train/bin/python; export HF_HOME=$W/hf_cache
M=$(ls -d $W/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/*/); U=http://127.0.0.1:$PORT; O=$L/serve_$TAG.results; cd $S/tpu
PM=${PM:-$M}      # the checkpoint served (default: the base model); M stays the tokenizer directory
met() { curl -s $U/metrics | grep -E "^vllm:(generation_tokens|prompt_tokens|prefix_cache_hits|prefix_cache_queries)(_total)?\{" | awk '{print $1, $2}' | sed 's/{[^}]*}//' | tr '\n' ' '; }
echo "RESULT {\"stage\": \"serve\", \"what\": \"cold start\", \"line\": \"$(RELOAD=1 bash serve.sh $PM policy $PORT $CHIP | tail -1)\"}" >> $O
$P check_serve.py --url $U/v1 --tok $M --sample $L/sample_$TAG.json 2>&1 | grep ^RESULT >> $O
$P bench_serve.py --url $U/v1 --tok $M --conc ${CONC:-1,16,64,128} --prompt-tokens 1024 --max-tokens 512 2>&1 | grep ^RESULT >> $O
if [ "${TEAMS:-1}" = 1 ]; then
  for spec in "2 8" "8 8"; do set -- $spec; m0=$(met); t0=$(date +%s)
    (cd $S/s3_math && timeout 1500 $P gen_teams.py --urls $U/v1 --tok $M --prompt m_plain --problems data/polaris_test.jsonl --offset $(( $1 * 10 )) --count $1 --teams-per $2 --n 4 \
       --inflight 64 --out $L/teams_${TAG}_$1x$2.jsonl > $L/teams_${TAG}_$1x$2.log 2>&1)
    echo "RESULT {\"stage\": \"serve\", \"what\": \"team rollouts\", \"problems\": $1, \"teams_per\": $2, \"agents\": $(( $1 * $2 * 4 )), \"wall_s\": $(( $(date +%s) - t0 )), \"teams_written\": $(wc -l < $L/teams_${TAG}_$1x$2.jsonl 2>/dev/null || echo 0), \"metrics_before\": \"$m0\", \"metrics_after\": \"$(met)\"}" >> $O
  done
fi
if [ "${RELOADTEST:-1}" = 1 ]; then
  $P make_weights.py --model $PM --out /dev/shm/w_same > /dev/null; $P make_weights.py --model $PM --out /dev/shm/w_noise --noise 0.2 > /dev/null
  gen() { curl -s $U/v1/completions -H 'Content-Type: application/json' -d '{"model":"policy","prompt":"The three most famous theorems in number theory are","max_tokens":48,"temperature":0}' | $P -c "import json,sys; print(json.load(sys.stdin)['choices'][0]['text'].replace(chr(10),' ')[:150])"; }
  g0=$(gen)
  for w in w_same w_noise w_same; do t0=$(date +%s.%N)
    r=$(curl -s -X POST $U/collective_rpc -H 'Content-Type: application/json' -d "{\"method\":\"load_weights_from\",\"args\":[\"/dev/shm/$w\"]}" | cut -c1-200 | tr -d '"\\'); curl -s -X POST $U/reset_prefix_cache > /dev/null
    t1=$(date +%s.%N); g=$(gen); echo "RESULT {\"stage\": \"serve\", \"what\": \"weight reload\", \"weights\": \"$w\", \"s\": $(echo "$t1 - $t0" | bc), \"reply\": \"$r\", \"same_text_as_before_any_reload\": $([ "$g" = "$g0" ] && echo true || echo false)}" >> $O
  done
fi
if [ "${RESTART:-1}" = 1 ]; then
  bash ops/stop_server.sh $PORT > /dev/null
  echo "RESULT {\"stage\": \"serve\", \"what\": \"warm start (second start, caches filled)\", \"line\": \"$(RELOAD=1 bash serve.sh $PM policy $PORT $CHIP | tail -1)\"}" >> $O
fi
echo "RESULT {\"stage\": \"serve\", \"what\": \"done\"}" >> $O
