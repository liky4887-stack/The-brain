#!/bin/bash
# sequential, fresh process per run, push after each run; skips rows already on the branch
cd "$(dirname "$0")/../../.." || exit 1
export HARNESS_SHA=ad5411fd1993cc488d229137a3f72141a5540ff0 GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=$HOME/git-askpass.sh
OUT=benchmarks/headtohead/ablation/results
for sys in A-m0 A-m05; do
 for seed in 101 102 103 104 105 106 107 108 109 110; do
  for rep in 1 2 3; do
   n=S-$seed-$sys-r$rep
   [ -f $OUT/$n.json ] && continue
   timeout 90 python3 benchmarks/headtohead/ablation/run_ablation_one.py S $seed $sys $rep $OUT > $OUT/$n.log 2>&1
   git add $OUT/$n.json $OUT/$n.log $OUT/$n.lots.json 2>/dev/null
   git commit -qm "ablation: $n (SYNTHETIC, ABLATION not product default) [skip ci]"
   for a in 1 2 3; do git push -q origin HEAD:refs/heads/feat/bench-ablation-margin0 && break; sleep 5; done
   echo "$n done $(date +%T)"
  done
 done
done
echo ABLATION ALL DONE
