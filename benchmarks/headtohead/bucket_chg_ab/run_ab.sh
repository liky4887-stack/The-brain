#!/bin/bash
cd "$(dirname "$0")/../../.." || exit 1
D=benchmarks/headtohead/bucket_chg_ab
: > $D/rows.jsonl
for seed in 121 122 123 124 125 126 127 128 129 130; do
 for arm in flat state; do
  timeout 90 python3 $D/run_ab_one.py $seed $arm >> $D/rows.jsonl 2>$D/err_${seed}_$arm.txt
 done
done
echo done
