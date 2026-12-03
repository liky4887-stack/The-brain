# KIT tablets set, mixer/reactor single-level protocol (PROPOSAL, nothing run, nothing downloaded beyond what the repo already holds)
Label on every report: "anonymised real-world-derived pharma plant data (KIT, Simonis), rescaled by the authors, origin of setup times unconfirmed, unit of setup time and capacity in conflict".
Source: https://data.mendeley.com/datasets/wt4s58xwj3/5 (DOI 10.17632/wt4s58xwj3.5). Licence read live from the Mendeley public API field data_licence: "CC BY 4.0" (v5). The data article https://pmc.ncbi.nlm.nih.gov/articles/PMC10405180/ is CC BY-NC-ND 4.0 and is text only; no article text or figures are copied into the repo. File data.xlsx sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2 (already verified earlier). Raw rows are not committed or logged; commit only protocol, mapping code, aggregates, DOI and hash.
Engine: main defaults untouched (allowance 0.15, bucket 30 s, day stage 8 s, weights default). No tuning, no merge, no spend, no contact.

## Why this set (page-stated, article PMC10405180)
- Nine instances "representative" with utilisation "on average higher than 80%".
- Packaging robots: "high production throughput and low setup times". Mixers/reactors: "medium production throughput and high setup times" (both quoted from the article, MEASURED). Setup is labour-driven (costed at 56.50 EUR/h x setup time).
- Real-world process data of a global tablets manufacturer, collected manually 2018/19, then anonymised in two stages (ids; then capacity, demand and costs rescaled to keep utilisation profile and relative cost structure).
- "Collection process has been performed manually" (MEASURED, article). NOT stated: whether setup times were timed or standard. Unconfirmed, stays so.
- Unit conflict (MEASURED, article vs sheet): article says setup times are "measured in hours" and capacity in hours per weekly shift model; the sheet column description says setup time "in days". Weekly capacity is 10 units per 1-week bucket (capacity 500 over 50 buckets), which cannot be 10 days/week.

## Instances (fixed now)
Single-level readings of the machines the article calls high-setup: bulking mixers OPER007 (in SET3), OPER008 (SET4), reactor OPER014 (SET5), plus OPER005 and OPER006 (the other bulking stages in SET1/SET2/SET5). Each machine is one single-machine instance, 50 weekly periods from 2018-02-05. Order of runs: OPER007, OPER008, OPER014, OPER005, OPER006. The packaging robots OPER001 to OPER004 were run before (MODEL001 to 004) and are not rerun.

## Mapping decisions (written before any outcome)
1. Items = materials made on that machine (BOMHeader rows with that machineid). Rate = 1/productiontime pieces per time unit (below).
2. Demand: the Demand sheet has external demand only for the finished materials. For a mixer/reactor, demand for its material m in a week = sum over BOMItem rows that name m (ratio = "Requested units of BOM item id if one unit of BOM header id should be produced", article PMC10405180 BOMItem field list, MEASURED; checked on SET3: header P007 on OPER003 lists item P041 with ratio 6, and P041 is made on OPER007, so the direction is parent header -> ingredient) x the parent's weekly external demand (APPROXIMATION, deviation: true need follows the parent's production timing, which a single-machine run does not have; parent external demand is the due-date proxy), in the same week (BOMHeader.leadtime = 0 on every row, MEASURED). The parent's own demand is read from Demand. This is the data model's own rule (BOMItem.ratio). Materials with no path to an external demand row are listed and dropped.
3. Horizon: the 50 weekly periods starting 2018-02-05 (the data model's horizon). Demand dated before 2018-02-05 or after the horizon is dropped and counted.
4. Initial stock and backlog: not in the sheets; start at zero and say so.
5. Setup matrix: SetupMatrix rows for the machine, from -> to, including P->P rows. Same-product P->P setups are not charged (engine charges setup only on a change of item); counted in the report as a deviation. Missing pairs are NOT filled (reported; engine flags no-rule pairs).
6. Lot sizes: lotsizemin/lotsizemax (days of campaign length) and batchsizefix are not modelled. Reported as a deviation per item.
7. Shelf life, scrap, cost fields: not modelled; dataset costs are not the engine objective and are only recomputed in the checker.
8. One planning week = one engine day bucket; capacity per bucket = capacity sheet value/50.

## Unit readings (labelled SENSITIVITY, not tuning, both run, never mixed)
MEASURED (article PMC10405180, re-read 3 Dec): the data-description table says setup times are "measured in hours"; the sheet descriptions say capacity, productiontime, setuptime and leadtime are in DAYS, and lotsizemin/lotsizemax are campaign LENGTHS IN DAYS (not units; an earlier draft wrongly said units). Capacity values are 500 or 750 over 50 weekly buckets, i.e. 10 or 15 per week.
Reading H: all three time fields (capacity, productiontime, setuptime) are hours. 1 unit = 60 min.
Reading D: all three are days, as the sheet says. 1 unit = 1440 min.
HYPOTHESIS (not verified): one unit for all three fields. Under that assumption the ratios setup:production:capacity are identical in H and D, so shares and shortfall should be identical and only the engine minute grid could differ. A mixed reading (e.g. setup in hours, capacity in days) is not run; if the owner wants it, it is a third labelled reading.
I run H and D once each and report them as one result if identical; no preference is chosen.

## Pre-run checks from the raw sheet (mapping only, no engine run)
For each machine: required machine time over the horizon (sum demand x productiontime), pooled ratio to capacity (500 or 750 total), number of items with demand, setup matrix completeness, mean off-diagonal setup. If the pooled ratio is above 0.90 the instance is reported infeasible-leaning and run only to show it, not used for any changeover reading.

## Metrics and report opening (same discipline as BSH)
- Independent checker re-reads the raw sheets: capacity violations per week, final shortfall and its causes (pooled ratio, mapping drops, time limit, engine behaviour) BEFORE any shortfall is mentioned as engine evidence.
- Report opens with the changeover share of used time in the plan (MEASURED) and, if the engine plan changeover is below index-order and random baselines, by how much; and what a 26.6% reduction of the plan changeover would mean in total time. If no machine has changeover above 5% of used time, say so as the result.
- Baselines: item-index order and mean of 200 seeded random orders of the same lots per machine-week (seed 0).
- A run counts as INVALID if elapsed time exceeds recorded solve time by more than 10 s; tool calls kept active.

## What this cannot settle
Anonymised and rescaled by the authors; the setup times' measurement method is unknown; single-level mapping drops the multi-level coupling and lot-size minima. The 26.6% changeover result is not claimed or tested unless the measured plan share is material.

## Open decisions for the owner
(1) Go/no-go on running this protocol. (2) Whether reading H and D are both run (default yes, one run each). No other decisions are open.
