#!/bin/bash
bash /root/work/sync_comm/kill_servers.sh
cd /root/work/rootfs && nohup python3 pull.py rocm/vllm rocm10.1.0_ubuntu24.04_py3.14-pytorch_2.13.0_vllm-0.29.0 /root/work/rootfs/v029 > pull029.log 2>&1 &
cd /root/work/sync_comm
nohup bash stress2.sh 0 sync > logs/stress2_0.out 2>&1 &
nohup bash stress2.sh 1 async --compilation-config '{"cudagraph_mode":"PIECEWISE"}' > logs/stress2_1.out 2>&1 &
nohup bash stress2.sh 2 async --enforce-eager > logs/stress2_2.out 2>&1 &
sleep 1; echo launched
