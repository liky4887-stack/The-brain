#!/bin/bash
cd "$(dirname "$0")/../../.." || exit 1
D=benchmarks/headtohead/diagnostic_v2seeds
: > $D/rows.jsonl
for seed in 111 112 113 114 115 116 117 118 119 120; do
 for arm in v1 v2; do
  BRAIN_LINKING_M=$arm timeout 90 python3 $D/run_b_one.py $seed $arm >> $D/rows.jsonl 2>$D/err_${seed}_$arm.txt
 done
done
echo done
