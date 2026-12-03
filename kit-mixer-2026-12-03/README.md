# KIT tablets set, mixer/reactor single-level runs

anonymised real-world-derived (KIT, Simonis), setup-time origin unconfirmed, unit conflict (H/D sensitivity). Not "measured data": the article does not state whether setup times were timed or standard.

Source: https://data.mendeley.com/datasets/wt4s58xwj3/5 (DOI 10.17632/wt4s58xwj3.5), licence CC BY 4.0 (v5, read from the Mendeley public API). Aggregates only: the raw dataset (`data.xlsx`, sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2) is NOT in this repo and no raw dataset rows are committed or logged.

## Contents

- `KIT_PROTOCOL.md`: protocol written before any run. Its text refers to `benchmarks/` paths; here the files live in `bench/kit_mixer/`.
- `kit_mixer.py`: mapper, runner and independent checker for one machine instance and one unit reading (H = hours, D = days; both run, never mixed). Only change from the received file: the `sys.path` line now points to `../../packages/brain-core`.
- `results/kit/`: aggregate result JSONs, readings H and D per machine. `OPER005_*.json`, `OPER006_*.json` are the engine runs kept; `OPER007_*.json` is display only (see below); `gate_OPER008.json`, `gate_OPER014.json` are the pre-run mapping gates for the two machines that were not run.

## Disclosures

1. Instance choice: OPER005 from SET1 and OPER006 from SET2 were chosen as the other bulking stages; the protocol names the machine list but this selection rationale is not in the protocol.
2. Zero-quantity demand rows were dropped before mapping: 60 (OPER005), 43 (OPER006), 184 (OPER007). This drop is not in the protocol.
3. Same-product setups (P->P rows in the setup matrix) are not charged by the engine (setup is charged only on a change of item). The effect is unquantified.
4. Mixer/reactor demand uses the parent's external demand as a due-date proxy: BOM ratio x parent weekly external demand in the same week. This is an approximation; the true need follows the parent's production timing, which a single-machine run does not have.
5. Runs were executed 2 at a time concurrently on 2 CPUs.
6. No bug was found, but the independent checker reuses the same demand table as the runner, so a demand-mapping error would not be caught by it.
7. Nothing else is modelled: lot-size min/max, batch size fix, shelf life, scrap and cost fields are not modelled.

## Run status per machine

- OPER007 (SET3): **failed load gate (pooled load ratio 1.106 > 0.90), display only.** Run only to show it; no engine conclusion is drawn from it.
- OPER008 (SET4) and OPER014 (SET5): **not run.** The setup matrix lacks the off-diagonal pairs (all from->to pairs with from != to are missing; only P->P rows exist). Only the pre-run gate aggregates are kept.
- OPER005 (SET1) and OPER006 (SET2): run under readings H and D.

## Status

Not rerun in this repo: the raw dataset was not available here, so `kit_mixer.py` has not been run from `bench/kit_mixer/`. Results are measured by the source worker's local runs; shortfall is not an engine-quality claim. Engine defaults untouched (allowance 0.15, bucket 30 s, day stage 8 s, default weights); no tuning, no merge.
