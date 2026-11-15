#!/bin/bash
for p in $(pgrep -f "judge_bench/queue[.]sh") $(pgrep -f "judge_bench/bench_model[.]sh") $(pgrep -f "judge_bench/run_judge[.]py"); do kill $p 2>/dev/null; done
for p in $(pgrep -f "served-model-name cand"); do kill $p 2>/dev/null; done; sleep 10
for p in $(pgrep -f "served-model-name cand") $(pgrep -f "hf download"); do kill -9 $p 2>/dev/null; done; sleep 3; echo stopped
