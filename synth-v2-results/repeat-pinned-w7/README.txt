SYNTHETIC data (Nordvik Metalworks, invented). Measurement only; no default changed. Branch feat/synth-e2e-v2.
Scenario base-u80-s11-w7 (seed 11, util 0.8, window 7). Each run = fresh process.
Pinned = env SYNTH_PIN=1: seq_num_workers=1 (CP-SAT single worker, library default seed) and BUCKET_NODE_LIMIT=10000000 (non-binding; buckets OPTIMAL). HiGHS threads/seed are NOT exposed by scipy.optimize.milp and are NOT pinned.
CI: run 46499368081 at SHA 1222029 (py 3.11.18, scipy 1.15.3, ortools 9.12.4544, 4 vCPU, BRAIN_LINKING_M=v2).
Earlier unpinned CI runs (46497714885, SHA cda5452) are in feat/synth-e2e-v2 docs/synth-v2-evidence/.
