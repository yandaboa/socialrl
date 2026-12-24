#!/bin/bash
# On the TPU VM after vm_setup.sh: the first round of the hardware probe, one job per chip, all in the background.
# Results: lines starting with RESULT in ~/work/logs/*.log and *.results (tpu_pull_logs.sh on the workstation copies them out).
W=$HOME/work; L=$W/logs; S=$W/sync_comm; P=$W/venv_train/bin/python; cd $S/tpu; export HF_HOME=$W/hf_cache PLAT=tpu
M=$(ls -d $W/hf_cache/hub/models--Qwen--Qwen3.5-4B-Base/snapshots/*/); JM=$(ls -d $W/hf_cache/hub/models--Qwen--Qwen3-4B-Instruct-2507/snapshots/*/); SFT=$W/ckpt/math/sft/update_45
# chip 0: compiled forward+backward without gradient checkpointing, transfer speeds, then the log-prob agreement with the server
(TPU_VISIBLE_DEVICES=0 $P probe_train.py --stage single --model $M --lens 1x1024,1x2048,4x1024,1x4096,4x2048,1x8192 --reps 3 --compile 1 --grad-ckpt 0 > $L/single_compile_nockpt.log 2>&1
 TPU_VISIBLE_DEVICES=0 $P probe_train.py --stage xfer --model $M > $L/xfer.log 2>&1
 for i in $(seq 120); do [ -f $L/sample_sft.json ] && break; sleep 10; done
 TPU_VISIBLE_DEVICES=0 $P probe_train.py --stage lpcheck --model $SFT --ref $L/sample_sft.json > $L/lpcheck.log 2>&1) &
# chip 1: policy server with the SFT checkpoint: start, request features, throughput, real team rollouts, weight reload, restart
(PM=$SFT bash ops/probe_serve.sh 8210 1 sft > $L/probe_serve_sft.log 2>&1) &
# chip 2: the base model with MTP drafts (its checkpoint has the MTP head): start and throughput only
(EXTRA_ARGS='--speculative-config {"method":"mtp","num_speculative_tokens":2}' TEAMS=0 RELOADTEST=0 RESTART=0 bash ops/probe_serve.sh 8211 2 mtp > $L/probe_serve_mtp.log 2>&1) &
# chip 3: the judge model with its 65k context
(echo "RESULT {\"stage\": \"judge\", \"line\": \"$(TEXT_ONLY=1 SEQS=64 bash serve.sh $JM judge 8100 3 65536 | tail -1)\"}" > $L/judge.results
 $P bench_serve.py --url http://127.0.0.1:8100/v1 --model judge --tok $JM --conc 4,16,32 --prompt-tokens 8192 --max-tokens 512 2>&1 | grep ^RESULT >> $L/judge.results) &
# chips 4-7: the sharded update (FSDP2 over tpu_dist), 4 processes
(TPU_VISIBLE_DEVICES=4,5,6,7 $P -m torch.tpu.distributed > $L/dist_env.txt 2> $L/dist_env.err; eval "$(sed 's/^/export /' $L/dist_env.txt)"
 TPU_VISIBLE_DEVICES=4,5,6,7 $P -m torch.distributed.run --nproc_per_node=4 probe_train.py --stage dist --model $M --n 16 --limit 4096 --lens 1000,2000,3000,4000 --reps 2 > $L/dist4_fsdp2.log 2>&1
 grep -q '"what": "step"' $L/dist4_fsdp2.log || TPU_PIN=1 TPU_VISIBLE_DEVICES=4,5,6,7 $P -m torch.distributed.run --nproc_per_node=4 probe_train.py --stage dist --model $M --n 16 --limit 4096 --lens 1000,2000,3000,4000 --reps 2 > $L/dist4_fsdp2_pin.log 2>&1
 # the same step with the host-memory optimizer (no collectives on the chips), eager and then compiled
 for v in TORCH_TPU_TOPOLOGY TORCH_TPU_SLICEBUILDER_ADDRESSES; do unset $v; done
 TPU_PIN=1 TPU_VISIBLE_DEVICES=4,5,6,7 $P -m torch.distributed.run --nproc_per_node=4 probe_train.py --stage dist --shard host --model $M --n 16 --limit 4096 --lens 1000,2000,3000,4000 --reps 2 > $L/dist4_host.log 2>&1
 TPU_PIN=1 TPU_VISIBLE_DEVICES=4,5,6,7 $P -m torch.distributed.run --nproc_per_node=4 probe_train.py --stage dist --shard host --compile 1 --grad-ckpt 0 --model $M --n 16 --limit 4096 --lens 1000,2000,3000,4000 --reps 3 > $L/dist4_host_compile.log 2>&1) &
wait; echo ROUND1_DONE > $L/round1.done
