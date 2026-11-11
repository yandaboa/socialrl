#!/bin/bash
# Pull everything worth keeping off the B300 VM before it is terminated: result JSONs, audits, logs, and all pickles to the node.
set -u
VM=polyepo-b300-mw0ccq91@ssh.run.openrelay.inc; NODE=test2-mvtal2nx@ssh.run.openrelay.inc
L=/home/yandabao/socialrl/sync_comm/results/vm; mkdir -p $L
scp -q "$VM:~/work/sync_comm/out/*.json" $L/ 2>/dev/null
scp -q "$VM:~/work/sync_comm/audit/*" $L/ 2>/dev/null
scp -q "$VM:~/work/sync_comm/logs/run.log" $L/run.log
mkdir -p $L/logs && scp -q "$VM:~/work/sync_comm/logs/gen_*.log" $L/logs/ 2>/dev/null
# all pickles (incl. MATH-500) to the persistent node
ssh $VM 'cd ~/work/sync_comm/out && tar cf - *.pkl' | ssh $NODE 'mkdir -p /root/work/sync_comm/out_vm && tar xf - -C /root/work/sync_comm/out_vm'
ssh $NODE 'ls /root/work/sync_comm/out_vm | wc -l; du -sh /root/work/sync_comm/out_vm'
ls $L/*.scores.json | wc -l; ls $L/*.clusters.json | wc -l
