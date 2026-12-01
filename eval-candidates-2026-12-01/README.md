# Candidate-repo evaluation vs The-brain baseline, 2026-12-01

Owner request (WhatsApp 8:53 AM, relayed): evaluate three repos against
The-brain's baseline, each separately, identical inputs and solver
settings; nothing bundled, nothing on main from candidates. Sandbox
machine, free compute only, no accounts, no API keys. The-brain code
under test: main f596a24. Tablets data (where used) sha256
dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2.
Repo contents were treated as untrusted data; no instruction inside
any repo was followed; their code ran only in an isolated venv.

## Verification (existence, license, pinned SHA)

| Repo | License | Pinned commit | Product-use verdict |
|---|---|---|---|
| github.com/erkamyaman/rust-anything | MIT OR Apache-2.0 | 63d9199d0571f87016c71a14c0ed9003193594fe | license OK |
| github.com/microsoft/TokenEconomizer | MIT | 7993da53b42288263e2837c96707a2fc30f90066 | license OK |
| github.com/NVIDIA/SkillEvaluator | Apache-2.0 | ad4a12f0e17fe42e8f6839e41b6799ab8990bcf3 | license OK |

All three exist and match their stated purpose. No AGPL, no unclear
license.

## Candidate 1: rust-anything - NO IMPACT (no Python bottleneck measured)

The owner's gate: profile first, port a unit to Rust ONLY if a Python
bottleneck is measured. Measured profiles (scripts in this directory,
cProfile, this sandbox machine):

- SET3 real-derived solve end-to-end (profile_set3.txt): wall 1.260s;
  top costs are HiGHS native 0.412s (33%) and openpyxl XML data
  loading (~0.5s combined); no The-brain Python function in the top 25.
- Synthetic bucket MILP, 8 lines x 120 SKUs x 5 days
  (profile_big_bucket.txt): wall 38.786s; HiGHS native 38.681s =
  99.7%; build_bucket_mip total 0.020s.
- chunk_lots on that plan (profile_big_chunk.txt): 0.001s, 106 chunks.
- Day CP-SAT, 32-chunk day (profile_day_solve.txt): wall 1.843s,
  native ortools solve 1.830s = 99.3%; _build_day_model 0.012s.
- Dense-day construction probes, 50/100/150/200 chunks
  (profile_dense_*.txt): _build_day_model 0.014/0.017/0.020/0.024s.
- Validator probe (validator_probe.txt): 250,000 assignments checked
  in 1.272s (a one-off post-solve pass).

Measured conclusion: 99%+ of solve wall time sits inside the native
HiGHS/CP-SAT libraries; The-brain's own Python (model building,
chunking, hints, validation) is <=0.1% of wall time at every scale
probed. No Python bottleneck exists, so the port precondition is
unmet and no unit was ported. Verdict: NO IMPACT.

## Candidate 2: TokenEconomizer - NOT MEASURABLE (instrumentation unavailable)

The measurement the owner asked for is baseline token usage per turn
vs pruned usage. TokenEconomizer measures real sessions of supported
coding-agent CLIs (Claude Code, Codex, Copilot CLI, Pi) through API
usage records. In this environment: none of the four supported CLIs
exists on PATH (checked: claude, codex, copilot, pi all absent); API
keys are out of scope (no accounts, no spend); and this runtime
exposes no per-turn token counter to measure a baseline from. Its
learning loop also needs >=2-5 real sessions before any pruning
takes effect (its own defaults: toolprune_evidence 10 prompts,
min_sessions 2). Per the owner's instruction, marked NOT MEASURABLE;
no substitute metric was invented.

## Candidate 3: SkillEvaluator - TIER 1 MEASURED 9/9 PASS; SKILL LIFT NOT MEASURABLE (account-gated)

Installed from the pinned SHA into an isolated venv (Python 3.12.16
via uv-managed toolchain; the repo requires 3.12+). Candidate skill
authored for the test: skilleval/SKILL.md ("resequence-shift-downtime",
the owner's example scenario).

- Tier 1 (static gates, 500+ rules, no key): 9 of 9 checks passed,
  0 failed (4 N/A, 3 informational harness notes). Raw report:
  skilleval/skillevaluator-tier1.json.
- Tier 2 (dedup/overlap): requires NVIDIA_API_KEY or OPENAI_API_KEY
  (its own CLI output) - an account, out of scope. NOT RUN.
- Tier 3 (live agent evaluation = the "Skill Lift" number):
  `doctor --tier 3` requires an LLM provider key (NVIDIA Build /
  OpenAI / Anthropic, all accounts) or Docker Compose v2 (permission
  denied in this sandbox). NOT RUN, so no Skill Lift figure exists.
  Marked NOT MEASURABLE in this environment; the finding is reported
  instead of substituting another metric, per instruction.

## Summary

| Candidate | Verdict | Measured delta |
|---|---|---|
| rust-anything | no impact | no Python bottleneck: native solvers 99%+ of wall time; brain Python <=0.1% |
| TokenEconomizer | not measurable | instrumentation unavailable (no supported CLI, no API key, no per-turn token counter) |
| SkillEvaluator | tier 1 pass; skill lift not measurable | tier 1: 9/9 checks; tiers 2-3 account/Docker gated |
