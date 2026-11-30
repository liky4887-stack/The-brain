#!/usr/bin/env bash
# SYNTHETIC v2 scenario matrix (invented company). usage: synth_v2_matrix.sh OUTDIR
set -u
OUT=${1:-out}
P="python benchmarks/synth_v2_run.py $OUT"
$P base-u80-s11-w7  11 0.80 --window 7
$P base-u80-s11-w14 11 0.80 --window 14 --paths
$P base-u80-s12-w14 12 0.80 --window 14
$P tight-u100-s11-w14 11 1.00 --window 14
$P over-u115-s11-w14 11 1.15 --window 14
$P calprobe-u80-s11-w14 11 0.80 --window 14 --calendar weekday
$P onhandprobe-u80-s11-w14 11 0.80 --window 14 --onhand 2000
