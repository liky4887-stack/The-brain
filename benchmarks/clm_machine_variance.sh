#!/usr/bin/env bash
# CLM machine-variance driver. Same code and inputs as the local replicate runs; only the machine differs.
# Usage: clm_machine_variance.sh REP_ID OUT_DIR   (run from repo root)
set -u
REP=${1:?}; OUT=${2:?}
mkdir -p "$OUT/inst" "$OUT/base" "$OUT/b30"
L="03 04 05 06 11 12 13 14 17 19 20"
for n in $L; do
  curl -fsSL "https://raw.githubusercontent.com/jmcolmenar/CLSP/main/instances/CLM-$n.txt" -o "$OUT/inst/CLM-$n.txt" || { echo "download failed $n" >&2; exit 3; }
done
( cd "$OUT/inst" && sha256sum -c "$OLDPWD/benchmarks/clm_instances.sha256" ) || { echo "instance hash mismatch" >&2; exit 4; }
{ echo "rep=$REP"; date -u; uname -a; nproc; grep -m1 'model name' /proc/cpuinfo; grep -m1 MemTotal /proc/meminfo; cat /proc/loadavg; python --version; python -m pip list 2>/dev/null | grep -iE "numpy|scipy|ortools|highspy|pydantic"; echo "BRAIN_LINKING_M=${BRAIN_LINKING_M:-<unset>}"; git rev-parse HEAD; } > "$OUT/machine.txt" 2>&1
for n in $L; do
  for k in base b30; do
    s=$(date +%s)
    if [ $k = b30 ]; then export CLM_CHG=0.30; else unset CLM_CHG; fi
    python benchmarks/clm_run_v2s.py "$OUT/inst/CLM-$n.txt" "$OUT/$k/CLM-$n.json" >/dev/null 2>"$OUT/$k/e$n.txt"
    echo "$k rep$REP $n rc=$? $(( $(date +%s)-s ))s loadavg=$(cut -d' ' -f1 /proc/loadavg)" >> "$OUT/progress.txt"
  done
done
echo DONE >> "$OUT/progress.txt"
