#!/bin/bash
source /root/work/env.sh; cd /root/work/run
while true; do python make_results.py > /dev/null 2>&1; sleep 600; done
