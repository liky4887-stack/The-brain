# Competitor comparison (public sources, 2026-11-29)

Owner request 2026-11-29 7:18 PM (relayed): compare all the competitors he sent (Makkook/DIOS, o9, and the rest of his 2026-11-25 5:00 PM list), deeply, against The-brain's measured state. This reverses the 2026-11-26 outside-review decision to publish no named-competitor claims. The owner's latest word applies. Every competitor statement below is attributed and labelled; no vendor statement is presented as fact.

## Labels
- **measured**: a result seen in this repo's runs, with SHA, run id or docs section.
- **vendor-claim**: stated by the vendor on its own page. Not verified.
- **third-party-opinion**: stated by someone else. Lokad reviews are written by a competing vendor and are labelled as such.
- **customer-report**: a user's own post in a vendor forum. Not independently verified.
- **inference**: my reading. Marked as judgment.
- **not verified**: could not be checked, reason given.

Method: public web search and page fetch on 2026-11-29. No sign-ups, no logins, no leaked or confidential material, no spend. Pages were read once; vendors change pages without notice.

## 1. The-brain, measured state (the yardstick)
All from this repo. Class matters: nothing here is real-customer data.
- Data: synthetic only (measured fact about the inputs). No real plant data has been run. Docs: HANDOFF.md, COUPLED-MEASUREMENTS.md.
- Scale ladder: 2048 independent plants, 141,608,152 vars, 49,501,928 rows, 666,396 assignments validated by an independent validator, 0 problems (run 45737026860, HANDOFF.md). This is a throughput and reliability test on independent plants, not a coupled-optimization result.
- Coupled problems (shared raw material and labor pools), n=2, 7 days, weights 50/1000/0.001: the monolith MIP proves optimality at about 2436.6 (seed 400012) and 2353.4 (seed 500015). The column-generation path on the same class carries a measured gap of about 17-19% on the base rows, driven by binding pool rows (supplier-only 18.3% / 17.5%, labor-only 4.0% / 5.0%). Mechanism not isolated (docs/WEIGHTS-AUDIT.md "H2 ladder", docs/SESSION-NOV29.md).
- v3 linking (exact reformulation, unmerged test branch): same optimum as v2, nodes 21,976 vs 352,168 and 13,363 vs 146,608, wall 81.4 vs 1564.6 s and 52.3 vs 687.9 s on two seeds (run 46258031633, docs/SESSION-NOV29.md section 3).
- Dense-day exact sequencing: plant 2245 day 5 is UNKNOWN at the default very-dense budget with 1 worker and decided with larger budgets. The input differs between runs (137 or 139 chunks) because the window-1 bucket MIP ends at a time limit (docs/SESSION-NOV29.md sections 2, 4-6).
- Pieces present in code (docs/ROADMAP.md, status as written there): rolling two-level planner, plant decomposition, local re-solve on machine-down (0.4 s, 0.968% units moved at Makkook-size synthetic), objective weight sliders and side-by-side scenarios, forecast zoo with ranges feeding safety stock, append-only audit log with decision latency, plain-words explanations, simulation twin and robustness score, copilot Q&A, routing, staffing, multi-tenant on-prem, commercial-solver pass-through, serving layer, CSV ingestion with data report. A web UI and a connector layer are placeholders (apps/web and apps/api hold README files only; measured by listing the directories). [2026-12-15 additions, each test-backed: intermittent-demand forecasting Croston/SBA/TSB with the ADI/CV2 screen (forecast/intermittent.py); (R,Q) reorder point and safety stock from service level with stochastic lead time (lotsizing/safety_stock.py); multi-vendor procurement allocation with exact capacity shadow prices (network/procurement.py); Erlang-C delay probability and queueing-based staffing levels (staffing/erlang.py).]
- Stated limits: the "capstone" 2M constraint / 30 min single-server gate is OPEN in ROADMAP.md; judged limits are 600 s and a 1% gap; every MIP row carries status, nodes, gap and bound.
- The number (beat-makkook metric, defined 2026-12-16): three frozen, harness-produced numbers, never a vendor claim. (1) Accuracy gap% against proven optima on the B1 benchmark (frozen criteria docs/b1-benchmark-spec.md, references bench/b1/reference_table.json, verdicts bench/b1/verdict.py, workflow b1-run.yml); allowed wording is "matched the proven optimum on N of M instances; maximum gap X%". (2) Routing gap to best-known at a fixed time budget (Stage-4 target at most 1% of CVRPLIB X best-known, ROADMAP; the derived-fixture CVRP slice bench/cvrp_derived scores against self-proven optima). (3) Replan latency and plan stability on the machine-down local re-solve (0.4 s, 0.968% units moved, measured). Capability coverage against Makkook's published 15 (section 2) is the fourth, qualitative row of the same scorecard. Improvement is claimed only when one of these numbers moves, with the run that produced it.

## 2. Makkook (DIOS)
Sources (all fetched 2026-11-29): makkook.ai/dios, makkook.ai/suites/manufacturing, makkook.ai/cases/multi-horizon-production-planning-for-high-complexity-glass-manufacturing, makkook.ai/resources/6-5-million-decisions-inside-one-hour-of-f-b-production-planning, makkook.ai/resources/is-it-just-another-ai-tool-what-we-told-the-sharks-on-shark-tank-egypt, sharktank.ahmed-ibrahim.com/en/makkook-ai/.

| Topic | What they say | Label |
|---|---|---|
| Core claim | DIOS encodes the operation into a decision model and returns "the mathematically provable best answer. Not a recommendation. The optimal decision." Also "billions of possible permutations in milliseconds". | vendor-claim |
| Method | Case page lists "Constraint Optimization (MILP/CP-SAT)", multi-horizon planning, execution-aware replanning, containerized microservices, deployed on-premise. | vendor-claim |
| Scope | Manufacturing suite lists 15 capabilities: capacity planning 6-18 months, lot sizing and BOM, shift-level sequencing, workforce, maintenance, quality, energy (time-of-use tariffs), multi-site, perishables and shelf life, campaigns, forecasting, inventory, procurement, real-time re-optimization, carbon. Blog: "more than 50 families of operational decisions". | vendor-claim |
| Size example | F&B plant: 17 lines, 96 slots, 4,001 SKUs, "6.5 million possible combinations", "more than 500,000 active constraints", nine competing goals. The 6.5M is a product of three counts, not a model size. | vendor-claim; the arithmetic is mine (17 x 96 x 4,001 = 6,529,632, measured by calculation) |
| Evidence | Glass-maker case lists impacts qualitatively ("changeover hours reduced", "OTIF improved") with no numbers. Blog: six implementations, 14 million EGP contract value, "more than 200% [return] in the first month" for one client. | vendor-claim; no number is published for gap, objective, solve time or baseline |
| Commercial | Annual license per engine plus implementation fee; go live in about 3 months; on-premise or private cloud; ERP, MES, WMS, SCADA integration. Shark Tank Egypt: ask 35M EGP for 5%, deal 35M EGP for 7% (third-party fan site). | vendor-claim; the deal is third-party, not verified |
| Team | Offices Cairo and Manama; Clutch lists 10-49 staff (via the fan site). | third-party, not verified |

Differences from The-brain:
- Same solver family (MILP and CP-SAT) as ours (measured fact about our stack; their stack is a vendor-claim).
- They publish no gap, no solver status, no benchmark, no bound. We publish status, nodes, gap and bound on every MIP row (measured). The claim "provably optimal" is not testable from public material. Our own data shows why it needs a bound: on the coupled class our CG path alone left 17-19% gap and dense days hit time limits (measured). Whether theirs do is not known.
- They sell a product with live integrations, a cockpit and customers; we have synthetic data, no UI, and CSV ingestion (measured by directory listing).
- Where they are better (judgment, from claims): breadth of decision families, on-prem deployment story with OT security, customer references, execution integration (ERP/MES/PLC), a planner-facing cockpit with Gantt, constraint explanations and audit (their glass case).
- Where we are better (measured): published, independently validated plan sizes, reproducible runs with pinned versions, stated gaps.
- Not verified: any DIOS performance number, the 2M constraints / 1.4M variables figure from the pitch (earlier memory note, auto-transcript, not found on their pages this time), customer results, staff size.

## 3. o9 Solutions
Sources: o9solutions.com/solutions/supply-chain-planning-docs, /solutions/production-scheduling, /news/o9-solutions-demonstrates-over-10x-faster-optimization-for-enterprise-supply-chain-planning-with-nvidia-cuopt (2026-07-23), lokad.com/review-of-o9solutions-com/ (2026-11-03).
- Platform (vendor-claim): "Digital Brain" with an Enterprise Knowledge Graph, unified data model across monthly, weekly, daily horizons, 30+ industries, scenario planning, order promising (ATP/CTP), drag-and-drop production scheduling, intra-day replanning, in-transit material visibility, sustainability constraints, AI agents, "touchless" automation.
- Solvers (vendor-claim): "heuristics, linear programming, mixed-integer programming, and third-party solvers"; production scheduling has a "constraint-based optimization solver". Solver-agnostic.
- Benchmark (vendor-claim, press release): NVIDIA cuOpt v26.06 on a B200 GPU solved an LP of about 30 million variables, 15.7 million constraints, 94 million nonzeros in 57.4 s, optimal status, vs 661.7 s for a CPU LP solver; objective within 0.008%. This is an LP (no integers). The release says cuOpt's MIP solver is "under active development". Not independently verified; dataset not public.
- Customer examples (vendor-claim): ABInBev, Estee Lauder ("approximately $400 million in inventory" redeployed).
- Third-party-opinion (Lokad, a competing vendor): scores o9 4.1/10 overall, says the public material does not specify the joint economic calculation; treat as opinion.
Differences: o9 spans demand, inventory, S&OP, financial planning and scheduling; The-brain is production planning and scheduling for plants only (measured scope). o9 states a bigger single LP (30M vars) than our largest single coupled MIP (tens of thousands of vars), but ours is an exact MIP with integers and gap reporting; theirs is LP with a stated 0.008% objective difference. Not the same class, so no comparison of sizes (rule: never compare across classes).
Where better (judgment): breadth, GPU path, templates, agents, financial integration. Where we are better (measured): MIP gap and bound reporting, validated assignments. Not verified: any customer outcome, solver internals, how often their MIP runs stop at a time limit.

## 4. Kinaxis (Maestro)
Sources: kinaxis.com/en/maestro-solver-studio, /en/solutions/enterprise-scheduling, press release 2026-03-16 (NVIDIA), lokad.com/review-of-kinaxis-com/.
- vendor-claim: concurrent planning in one in-memory model; scheduling with constraint-aware schedules and re-optimization; Solver Studio lets customers write heuristics and optimization, with Gurobi-powered "Advanced Solver Studio".
- vendor-claim (press release): on a semiconductor model of nearly 50 million decision variables, 40,000+ SKUs, six quarters daily, planning cycle from over 3 hours to about 17 minutes (up to 12x), core solve 23x faster with cuOpt "while maintaining comparable solution quality"; 400+ enterprises, 250,000 scenarios a month. No gap or status published.
- third-party-opinion (Lokad): 4.6/10; strongest contribution is the computational engine.
Differences: their headline is speed of replan and scenario volume; ours is bound and gap. They allow customer algorithms inside the platform; we have solver pass-through (measured, ROADMAP). Where better (judgment): scenario throughput, ecosystem, 400+ customers (claimed). Not verified: quality claim ("comparable") since no number or bound is given.

## 5. RELEX
Sources: relexsolutions.com/resources/production-planning-and-scheduling-software/ (2026-03-17), news of the Optimity acquisition (2024-01-04).
- vendor-claim: production planning balances constraints and costs through "optimization, heuristics, and automation"; scheduling to reduce changeover; Optimity acquired (80+ customers in food and beverage and complex manufacturing, per the release) to add planning and scheduling to a demand and retail platform. IDC MarketScape leader status for advanced production planning and scheduling appears in a page title seen in search only (not opened).
Differences: closest to our food and beverage focus after acquisition. Forecast and inventory heritage; no public gap. Where better (judgment): integration of demand forecast with production, retail data, customers. Not verified: solver quality.

## 6. Blue Yonder
Sources: blueyonder.com/solutions/supply-chain-planning/production-planning, info.blueyonder.com FAQ on APS (2026-11-26).
- vendor-claim: "LP optimization and capacity constraints", balances fill rates against changeovers, in-memory planning, "20% improvement in order fill rate", "up to 30% reduction in production scheduling and inventory" (no baseline or study named on the page), "a wide range of optimization and heuristic techniques".
Differences: states heuristics openly; no bound. Where better (judgment): suite breadth, MES integration. Not verified: the percentages (no source or baseline).

## 7. SAP IBP
Sources: learning.sap.com order-based Supply Optimizer lesson, community.sap.com blog "IBP for Supply Optimizer: the mathematics behind" (2015-04-17), community.sap.com Q&A on a technical gap (2024-09-03, SAP staff answers), existing note COMPETITIVE-NOTES.md (SAP MIP paper DOI 10.4208/jcm.1905-m2019-0055).
- vendor documentation: the optimizer builds a MILP and "can be solved to a mathematically proven optimal solution"; minimizes total cost; hard constraints are semi-hard (pseudo-hard, very high violation cost) to avoid infeasibility; non-deliveries carry penalty costs and demand priority is expressed by cost; lot size handled with binaries; discretization horizon limits binaries; product decomposition into subproblems; setup costs are explicitly not modeled in the supply optimizer (they belong to PP/DS).
- vendor-staff statement (Q&A): optimality tolerance is 1e-6 (raised to 1e-5 on numerical trouble) and not user-configurable; a "technical gap" is reported in the run details.
- customer-report (same Q&A): a run with 8 million continuous, 28,000 discrete, 16,000 binary variables and 2 million linear constraints solved in 2,500 s against a 15,000 s limit.
Correction to earlier notes: COMPETITIVE-NOTES.md said no public bound is found for SAP. SAP documents an optimality tolerance and a reported gap in run details. It still publishes no customer-plan gap. Of the whole list, SAP is the closest on method (MILP with a stated tolerance).
Differences: we judge at 1% gap and 600 s and report bound per row; SAP uses 1e-6 with a runtime cap, product decomposition, and soft-violation penalties. They do not model setups in this optimizer; we do (sequence-dependent changeovers in the day model, measured in our validator). Where better (judgment): demand priority by cost, pegging, deployment optimizer, network scope, enterprise integration.

## 8. Oracle Supply Chain Planning
Sources: docs.oracle.com constraint-based supply planning overview (25d).
- vendor documentation: a constrained plan moves orders earlier or to alternates; "as a last resort, overloads resource and supplier capacity"; resource and supplier capacities are soft constraints; lead times are hard constraints. Fusion Cloud SCM also lists production scheduling (docs pages seen in search).
Differences: documented behavior is heuristic-style constraint handling with soft capacity, not an exact optimum with a bound (inference from the page; the page does not say what algorithm runs). We treat capacity as hard in the validator (measured). Where better (judgment): ERP-native.

## 9. Anaplan
Sources: anaplan.com/use-case/production-planning-software/.
- vendor-claim: scenario modeling for production, materials and capacity; "optimized production plan based on objectives"; customer quotes (4-6 days or 10 days inventory removed); IDC MarketScape Leader (supply chain planning overall 2024).
- Inference: connected-planning spreadsheet-style platform; the page names no solver. Not verified: any exact optimization.

## 10. ToolsGroup
Sources: toolsgroup.com/industries/manufacturing/.
- vendor-claim: probabilistic forecasting and multi-echelon inventory, "decision intelligence that models every constraint", and aggregate outcomes: 17% service increase, $8.5M working capital release, 20% inventory reduction; "99%+ product availability", "40% reduction in inventory", "90% less planner workload" (aggregate, no study named).
Differences: strength is probabilistic demand and inventory under uncertainty, which we only touch through forecast ranges and safety stock. Not verified: all percentages.

## 11. Slimstock (Slim4)
Sources: slimstock.com/platform/.
- vendor-claim: 1,700+ customers; up to 30% inventory reduction; forecasting, inventory optimization, MEIO, network balancing, shelf-life management.
Differences: inventory and replenishment, no production sequencing. Not a one-for-one competitor (the owner said the same). Not verified: percentages.

## 12. DELMIA Quintiq
Sources: 3ds.com/products/delmia/quintiq/optimized-planning, events.3ds.com Quintiq optimizer webinar PDF (2024-09-26).
- vendor-claim: five optimization technologies (mathematical programming, constraint programming, path optimization, graph programming, proprietary language Quill); "world records" on VRPTW and flexible job shop; "guaranteed 5% improvement in operational efficiency"; ROI within six months.
- vendor statement (webinar, notable honesty): some techniques guarantee optimality within the model, others return the best solution found within a time limit, heuristics return one solution without evaluating quality; most optimizers combine optimization and heuristics.
Differences: strongest optimization culture on the list; large custom-solution model. Where better (judgment): metaheuristics and route/scheduling craft, per-customer tailored optimizers, decades of deployments. We have a routing module solved to a published instance (ROADMAP, X-n101-k25) but have not compared to their records. Not verified: record claims, the 5% guarantee terms.

## 13. Cross-cutting (judgment unless labelled)
1. In a bounded search (the public pages listed in sections 2-12 and 18.2, each read once on 2026-11-29 to 2026-12-01) no vendor page was found that publishes a gap on a customer plan. This is a bounded-search finding, not a general claim. The exception that matters is SAP's documented tolerance and technical gap, plus Quintiq's honest webinar slide. Our edge (measured): stated bounds and independent validation on every row. Our weakness (measured): synthetic data only and no customer deployment.
2. Everyone sells breadth: demand, inventory, S&OP, execution integration, UI. We have plant-level planning engine only. That is a scope choice, not a defect.
3. GPU solvers: two vendors (o9, Kinaxis) claim 10-23x on large LPs with NVIDIA cuOpt. Both say MIP on GPU is still developing. Our class is MIP with integers; the GPU claim does not apply to it yet. Free runners have no GPU (measured fact about the GitHub-hosted runners we use), so we cannot test it at no cost.
4. Heuristic honesty: Oracle (soft capacity), Blue Yonder ("optimization and heuristic techniques"), Quintiq (webinar) are open that plans are not always optimal. Makkook is the most absolute ("provably best").

## 14. Gap list: what The-brain lacks that is worth adding
Priority is judgment, ranked by (a) a measured weakness in our own results, (b) the number of vendors that offer the feature, (c) cost to build and test on free compute.

| # | Gap | Evidence | Vendors | Cost |
|---|---|---|---|---|
| G1 | Demand priority and hard max-lateness in the rolling solver (priority and maxlateness fields exist in records but are ignored; rolling code has no use of them) | FREPLE-MAP.md; rechecked by grep 2026-11-29: priority, minshipment and maxlateness appear only in records, ingest and store code, not in rolling/ or solvers/ | SAP (non-delivery cost by priority), Makkook (customer priority goal), frePPLe | low |
| G2 | Safety-stock soft term in the bucket objective (buffer.minimum ignored by the objective today; forecast ranges already compute it) | FREPLE-MAP.md, ROADMAP Stage 3 | SAP, Slimstock, ToolsGroup, Makkook | medium |
| G3 | Per-demand pegging and "why late" lists (only aggregate problem strings exist) | FREPLE-MAP.md | SAP order-based pegging, Makkook constraint explanations | medium |
| G4 | Real or public-benchmark validation: our data is synthetic. Run published instances with known best objectives (MIPLIB 2017 planning instances, Trigeiro lot-sizing, the Zenodo process-industries dataset after its license is verified) | COMPETITIVE-NOTES.md open resources list; licenses for Zenodo, EMRPS, Mendeley not verified | all, since customers are their evidence | medium, free |
| G5 | Coupled-resource convergence (CG gap 17-19% with binding pools; mechanism not isolated) | WEIGHTS-AUDIT.md H2 ladder | none publish; our own weakness | high, research |
| G6 | v3 linking for rolling windows (inv0 empty is required today) and CG (v3 test is monolith-only, n=2) | SESSION-NOV29.md section 3; branch unmerged by the owner's decision | none | medium; merge needs the owner |
| G7 | Order promising (ATP/CTP) from the committed plan | o9, Kinaxis | o9 | medium |
| G8 | Shelf-life and perishables constraints, campaign grouping, maintenance windows (absent from model spec per FREPLE-MAP) | FREPLE-MAP.md table | Makkook, Slimstock, o9 | medium each |
| G9 | Execution-aware replanning loop with ERP/MES connectors and a cockpit UI (placeholders only) | directory listing | Makkook, Kinaxis, o9 | high; no spend, no customer systems to connect |
| G10 | Probabilistic or stochastic planning under demand and lead-time uncertainty (only forecast ranges today) | ROADMAP Stage 3 | ToolsGroup, Kinaxis (partner) | high |
| G11 | Dense-day budget scaling with chunk count | SESSION-NOV29.md sections 2, 4-6 | none | owner decided the default stays; a config option is not a default change |
Not pursued (reasons): GPU MIP (no GPU on free runners, vendors themselves say MIP is immature); route-optimization records (no comparison data); sustainability and carbon constraints (no measured need, no customer).

## 15. What could not be verified, and why
- All vendor performance, customer and percentage claims: no independent source; no access to their products (no sign-ups allowed).
- Makkook staff size, deal terms, customer list: only from the vendor and a fan site.
- Which algorithm Oracle, Anaplan and ToolsGroup run: not stated on the public pages read.
- Makkook's 2M constraints / 1.4M variables figure: not on their pages this time; the earlier memory is an auto-transcript.
- RELEX's IDC ranking: seen in a search result title only.
- Lokad scores: third-party opinion from a competing vendor, not used as a fact.
- Pages were read once on 2026-11-29; vendors change them.

## 15. Implementation log

### G1 implemented (opt-in), merged at 0e21394 (CI green on that SHA)
- What: `ObjectiveWeights.priority_weighting` and `enforce_maxlateness`, both default off, in rolling/two_level.py. Both are covered by the weights guard, so rows with different switches are not comparable.
- Tested (measured): 8 new tests in tests/test_priority_maxlateness.py plus guard tests; a bit-identity test shows the default objective is unchanged.
- Not measured: effect on plant-scale rows (no run done; reason: no new 2245 runs without a measured reason).
- Limits (inference from code): priority is resolved per SKU, not per demand; backlog carried into a later rolling window loses its maxlateness bound; the 1/(1+p) mapping is judgment, not calibrated.

### G2 implemented (opt-in), merged at 6df3a7a (CI green on that SHA)
- What: `ObjectiveWeights.safety_weight` (default 0.0). When above 0, each active SKU's `Buffer.minimum` is a soft target; a shortfall variable per SKU-day is priced at `safety_weight`. Soft, so it cannot make a window infeasible. The weights guard refuses rows with different values.
- Tested (measured): 6 tests in tests/test_safety_stock.py: default bit-identical, stock built when on (80 vs 50 units on a toy case), soft with an unreachable minimum, zero minimum adds nothing, guard.
- Not measured: plant-scale effect and rolling windows (reason: no run done; no new 2245 runs).
- Limits (inference from code): SKUs with no demand in the window get no term; `safety_weight` must exceed `early` to hold stock.

### G3 implemented (analysis only), branch feat/why-late
- What: `brain_core/rolling/why_late.py`, `why_late(...)`: pegs a bucket plan's production to demands FIFO per SKU and returns, per demand, covered day, lateness in days and a reason code. No solver input changes.
- Reason codes are measured facts about the plan (`eligible_lines_full`, `capacity_free_before_due`, `not_produced_in_window`, `on_time`), not causes reported by the solver. For `capacity_free_before_due` the reason for the solver's choice is not determined.
- Tested (measured): 5 tests in tests/test_why_late.py on toy plants.
- Not measured: behaviour on plant-scale plans and rolling windows (reason: no run done). Limits (inference from code): bucket plans only, day granularity, no multi-level material causes, only demands due inside the window.

### G4 licence check (2026-11-29): nothing run
User decision: licences first; if a licence is unclear, run nothing.
- Zenodo process-industries benchmark (doi 10.5281/zenodo.16545118, record page https://zenodo.org/records/16545118): the page text read by the fetch tool shows "Open" access but no licence name. Licence UNCLEAR, so nothing run. Open access is not a licence.
- MIPLIB 2017 (https://miplib.zib.de/; paper https://link.springer.com/article/10.1007/s12532-020-00194-3): the paper states each submission carries its own licence, with CC BY-SA 4.0 as the default and others allowed. The licence is per instance and not checked for any instance here, so UNCLEAR per instance; nothing run.
- Trigeiro lot-sizing instances: no source or licence page read in this session. UNCLEAR; nothing run.
- Status: G4 not done. Reason: no licence verified. To proceed, pick specific instances and read their licence file first.

## 16. Priority from the measurements (written 2026-11-29, after G1 to G4 and G6)
User instruction (8:36 to 8:38 PM, via the parent): choose the order from what the measurements show is weakest; where a measurement does not support a stage, write "not supported" with the reason and move on.

Evidence used (all measured, in this repo):
- E1: CG LP bound vs monolith integer, n=2, pools 0.9/0.9: 18.83% (400012, monolith incumbent, gap 4.11%) and 17.35% (500015, incumbent, gap 2.33%). With no binding pool row the gap is 0 on both seeds. Supplier rows alone: 18.32% and 17.53%. Labor rows alone: 3.97% and 5.02%. (docs/WEIGHTS-AUDIT.md, H2 ladder, run 46254615446.)
- E2: linking v3 vs v2 on the monolith (docs/SESSION-NOV29.md section 3) and in rolling and CG (section 7: rolling supported at one size, CG mixed).
- E3: G1 to G3 are default-off or read-only. No plant-scale effect was measured for G1 or G2.

| Rank | Gap | Status | Evidence and reason |
|---|---|---|---|
| 1 | G6 v3 for rolling and CG | done, merged opt-in, CG mixed | E2 |
| 2 | G5 coupled-resource convergence | SUPPORTED as measurement, NOT SUPPORTED as a solver change | E1 is the largest measured weakness (17 to 19%), and it sits in the supplier pool rows. The per-material diagnostic (SESSION-NOV29 section 8, run 46297034928) found no single material carries it (1.36 to 8.13% each) and the effects are not additive; mechanism still not isolated, so a cut or reformulation would be a guess. Supported next step: leave-one-out and pair runs, free CI. |
| 3 | G7 ATP from the plan | NOT SUPPORTED by measurement | No measurement in this repo shows a weakness here; the only evidence is vendor claims (o9, Kinaxis). Judgment: cheap as a read-only analysis like G3. Not started. |
| 4 | G8 shelf life, campaign grouping, maintenance windows | NOT SUPPORTED by measurement | Model-spec absence (FREPLE-MAP), no measured effect on any result. |
| 5 | G9 ERP/MES connectors and cockpit | NOT SUPPORTED | Needs customer systems and a UI; no measurement; free-compute and no-signup limits leave nothing to test. |
| 6 | G10 stochastic planning | NOT SUPPORTED | Only forecast ranges exist; no measurement of a decision gap; high effort. |
| 7 | G11 dense-day budget scaling | stays a documented limit | User decision: the default stays. |
Labels: ranks are judgment ordered by E1 and E2; each "not supported" is about the evidence, not about whether the feature is useful.

## 17. Open-source and APS competitors added, and non-engine gaps (2026-11-30, owner voice note 3:36 PM)
Request: find competitors' strengths and our weaknesses (website, code quality, engine strength, anything else), turn weaknesses into strengths, start, return only when needed. Method as above: public pages read once on 2026-11-30, no sign-ups, no spend. Labels as in the Labels section. Stated limits: G7-G10 stay on hold (owner), default linking M stays v2, objective weights fixed, no engine change is made here. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]

### 17.1 Added competitors (all attributed, none verified by us)
| Competitor | Strengths as published | Label | Source |
|---|---|---|---|
| frePPLe (Community edition MIT; Enterprise, Cloud) | finished planning application with finite-capacity and finite-material plans; planner screens with drag-and-drop rescheduling on rush orders, breakdowns, staff absence; Odoo integration, REST API, CSV/Excel, database access; published PoC (2,000-5,000 EUR) and implementation (5,000-25,000 EUR) price ranges | third-party-opinion (productionschedulingreviews.com, verified by that site 2026-10-15) plus vendor-claim (frepple.com) | https://productionschedulingreviews.com/compare/frepple-vs-optaplanner-timefold/ , https://frepple.com/blog/community-edition-vs-enterprise-edition/ |
| Timefold Solver (Apache-2.0) | embeddable constraint solver with stateless REST/JSON API; v2.0 released 2026-04-22 with a Neighborhoods API "to escape local optima" and faster solving; maintainers say they model "dozens, even hundreds of constraints" and "do not pay much attention to academic datasets" | vendor-claim | https://timefold.ai/blog/timefold-solver-2-0-release , https://github.com/TimefoldAI/timefold-solver/discussions/2527 |
| Asprova (APS) | one scheduling system for orders across short, mid and long horizons with daily updates; alternative resources and materials; regular releases (Ver.18.1 dated 2026-05-29) | vendor-claim | https://www.asprova.eu/en/asprova-distinct-advantages/ , https://www.asprova.com/en/asprova/newfeature/ver1810.html |
| Eyelit, Siemens Opcenter APS, PlanetTogether, Plex, Simio and others (compared by Eyelit) | comparison axes: constraint modelling depth, changeover optimisation, batch resources (ovens, autoclaves), replanning with memory (minimise disruption), ATP/CTP, execution (MES) integration, configuration approach | third-party-opinion; the publisher Eyelit is itself a competitor | https://www.eyelit.com/resource/10-best-advanced-planning-and-scheduling-software |

Reading (inference): the open-source rivals win on a finished product surface (UI, connectors, a documented API, licence, price transparency), not on published optimality evidence. Neither publishes a gap or a bound in the pages read. That evidence is where this repo already differs (measured: status, nodes, gap, bound on every MIP row; independent validator on every plan).

### 17.2 Our weaknesses, measured from this repo on 2026-11-30 (listing and grep, main at the SHA of this commit's parent)
| # | Weakness | Measurement | Fix class |
|---|---|---|---|
| W1 | README out of date | last changed 2026-11-25; said "No API, no UI, no database yet" and omitted rolling, guards, serving, reschedule, explain, cockpit | docs, done in this commit |
| W2 | No licence file | `git ls-files` finds no LICENSE, CONTRIBUTING, CHANGELOG or SECURITY file; GitHub API reports no licence | owner decision (choice of licence is legal); NOT done |
| W3 | Lint covers only error-class rules | ci.yml runs `ruff check --select` on 20 rules (undefined names, broken formats); no type check, no coverage measurement | CI change; low risk but not done here |
| W4 | No planner-facing UI or connectors | apps/web and apps/api hold one-line placeholder READMEs; serving/ has a queue, stdlib HTTP API and worker | scope decision (G9 on hold) |
| W5 | No real-customer data run | only synthetic plants and one anonymised real-derived smoke run (REAL-DATA-DISCOVERY.md); nbsdc inquiry pending | external, pending |
| W6 | Gap and dense-day limits on hard classes | CG path 17-19% LP-to-integer gap on coupled class; plant 2245 day 5 UNKNOWN at default budget (section 1) | engine; measured, mechanism not isolated, no guess |
| W7 | Model scope narrower than vendors list | no shelf life, per-machine rates (one rate per SKU), multi-stage BOM in the day model; seen in the tablets and car-seat mapping attempts (REAL-DATA-DISCOVERY.md) | engine scope; G8 on hold |
| W8 | No website | no site or Pages in repo; GitHub Pages terms prohibit customer-facing hosting (DECISIONS.md) | owner decision |

### 17.3 What was started
- W1: README rewritten from the repo state (listing of modules, serving, benchmarks, honesty rules, how to run tests, status of UI/API, licence status stated as "none yet"). Docs only.
- Everything else is listed as not started with its reason: W2, W4, W8 need an owner decision; W3 is a CI change that does not alter results but is held until he agrees to stricter lint (a stricter rule set would fail the current code base, not measured); W5 waits on data; W6 and W7 are engine changes held by standing decisions and the G7-G10 hold.
- Not supported: any claim that a competitor's engine is weaker or stronger. Nothing here compares solver quality across vendors.

## 18. Feature comparison for the website decision (2026-12-01)

Owner request 2026-12-01 1:24 AM (relayed): for every competitor, what functions they have versus what The-brain has today, and what The-brain is missing to be better, before the website is built. Labels as in the Labels section. "we have" means measured in this repo (code plus a test or run); vendor functions are vendor-claim unless labelled otherwise. New pages were read once on 2026-12-01.

### 18.1 The-brain function inventory (measured, main 9517f7d)
- Engine: rolling two-level planner (HiGHS bucket MIP, CP-SAT day sequencing), linking M v2 default (v3 merged opt-in), plant decomposition, column-generation path (opt-in), commercial-solver pass-through. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]
- Planning functions: sequence-dependent setups with a setup matrix, lot sizing, backlogging, freeze windows, machine-down and rush-order local reschedule, weight sliders with side-by-side scenarios, forecast zoo with ranges feeding safety stock, safety-stock soft term (opt-in, default off), demand priority weighting and max-lateness enforcement (opt-in, default off), why-late per-demand pegging (analysis only), ATP/CTP order promising (read-only, rolling/atp_ctp.py, 2026-12-01), plain-words explanations, copilot Q&A over the full rolling result, cockpit payload, append-only audit log, simulation twin with robustness score, routing and staffing modules, CSV ingestion with data report and score, serving queue with stdlib HTTP API, multi-tenant on-prem design. [2026-12-15: intermittent-demand methods (Croston/SBA/TSB, ADI/CV2 classification), service-level reorder point with demand and lead-time variability, multi-vendor procurement allocation priced by exact capacity shadow prices, Erlang-C staffing-to-SLA levels - all with brute-force/oracle tests, docs/BOOKS.md entries.]
- Evidence: status, nodes, gap and bound on every MIP row; independent validator and a second raw-data checker on plans; verification gate tooling on main (docs/SYNTHETIC-GATE.md).
- Data origin: synthetic, plus one anonymised real-derived dataset (Mendeley wt4s58xwj3 v5, CC BY 4.0, MODEL001-004 single-level, run 2026-11-30, docs/REAL-DATA-DISCOVERY.md). No real customer plant.
- Absent (measured by listing/grep): planner UI, ERP/MES connectors, website (apps/web and apps/api are placeholders); shelf-life constraints, multi-level BOM in the day model, ATP/CTP, campaign grouping, maintenance windows, per-machine rates (FREPLE-MAP.md, REAL-DATA-DISCOVERY.md).

### 18.2 Functions by competitor (all vendor-claim unless labelled)
| Competitor | Functions published (2026-12-01 pages) | Source |
|---|---|---|
| Makkook DIOS | 15 capabilities incl. lot sizing and BOM, shift-level sequencing, perishables and shelf life, campaigns, energy tariffs, multi-site, real-time re-optimization; on-prem; ERP/MES/SCADA integration; planner cockpit | makkook.ai pages read 2026-11-29 (section 2) |
| o9 | EKG data model, monthly-to-daily horizons, ATP/CTP order promising, drag-and-drop scheduling, intra-day replanning, heuristics/LP/MIP/third-party solvers, AI agents | o9solutions.com pages read 2026-11-29 (section 3) |
| Siemens Opcenter APS (Preactor) | BOM-level planning (explode planning BOM, plan lower levels the same way), order ranking/weighting, concurrent and interoperation constraint modelling, custom material-consumption rules, changeover minimization rules, interactive MPS editing on stock/capacity graphs, ERP/MES integration, free Express edition | siemens.com/en-us/technology/preactor-aps/ read 2026-12-01 |
| DELMIA Ortems | shelf-life modelling inside optimization and pegging, lot expiration alerts and KPI, perishability-aware lot allocation, F&B focus | solfins.com blog describing the Ortems F&B solution (third-party description, 2025-03-26) read 2026-12-01; the 3ds.com product page itself could not be fetched (not verified directly) |
| PlanetTogether (CAI) | finite-capacity scheduling, weighted rules engine, what-if scenarios, manual adjustments (machine offline, expedite), publish schedule back to ERP, Excel/ERP import, shop-floor execution feedback via Parsable | planettogether.com read 2026-12-01 |
| CyberPlan (Cybertec/Zucchetti) | medium/long-term planning with factory constraints, resource saturation analysis, MRP/CRP missing-materials check per order, interactive and simulative detail scheduling, sequence optimization per resource, KPI dashboards | cyberplan.it read 2026-12-01 |
| Asprova | one scheduling system across short/mid/long horizons, alternative resources and materials, daily updates | asprova.eu read 2026-11-30 (section 17.1) |
| Infor APS (CloudSuite) | demand-vs-plan projection per order, planned-order firming, finite and infinite modes, ATP button (infinite) and CTP button (finite), "every lateness cause for every demand in the plan" | docs.infor.com APS overview (2026.10) read 2026-12-01 (vendor documentation) |
| OMP (Unison Planning) | multi-KPI multi-constraint solvers, finite and infinite scheduling combined, planning-execution integration | omp.com/solution/technology/scheduling read 2026-12-01 |
| Plex (Rockwell) | MRP recommendations, finite capacity trade-offs, level-loading across alternative work centers, customer delivery dates from actual availability (CTP), Kanban pull, MES-native | plex.rockwellautomation.com read 2026-12-01 |
| Aptean (F&B) | finite load on work/machine centers, manual or attribute-based automatic scheduling, capacity-load visibility per resource per period; Business Central F&B add-on | appsource.microsoft.com Aptean Production Scheduling for F&B read 2026-12-01 |
| frePPLe | finished planning app, drag-and-drop rescheduling, Odoo integration, REST API, published price ranges | section 17.1 (2026-11-30) |
| Kinaxis, RELEX/Optimity, Blue Yonder, SAP IBP, Oracle, Anaplan, ToolsGroup, Slimstock, DELMIA Quintiq | see sections 4-12 (2026-11-29); SAP documents an optimality tolerance and technical gap; Quintiq documents time-limit behaviour | sections 4-12 |

### 18.3 They have, we have (measured on our side)
Finite-capacity planning and scheduling; sequence-dependent changeovers; lot sizing; backlogging; what-if scenarios (weight sliders); disruption reschedule (machine down, rush order); data import with a quality report; lateness analysis; audit trail. Vendor side is vendor-claim, ours is measured.

### 18.4 They have, we lack (ranked gap list, judgment with reasons)
Ranking rule: (a) a measured weakness or measured data need on our side, (b) how many vendors publish the function, (c) cost on free compute. G9-class items (UI, connectors) are excluded per the owner's 2026-12-01 1:25 AM instruction.

| # | Missing function | Reason for rank | Vendors publishing it |
|---|---|---|---|
| F1 | Shelf-life / perishability constraints in planning and pegging | The one real-derived dataset we ran carries shelf-life fields, and FIFO stock age exceeded the shelf-life value in measured rows (REAL-DATA-DISCOVERY.md, MODEL003 224 days vs 50); Ortems, Makkook, Slimstock and Preactor all publish it; medium cost as an opt-in | Ortems, Makkook, Slimstock, Preactor |
| F2 | ATP/CTP order promising from the committed plan | BUILT 2026-12-01: read-only promise() over the solved bucket plan (rolling/atp_ctp.py, tests/test_atp_ctp.py); limits in its docstring | o9, Infor, Plex, Kinaxis |
| F3 | Multi-level BOM in the day model | STAGE 1 (explosion) + STAGE 2 (opt-in link_bom balance rows in the bucket MILP, default bit-identical, v3 rejects) BUILT 2026-12-01: rolling/bom_explosion.py, build_bucket_mip link_bom, solve_window pass-through + validator BOM timing findings (stage 3a) + day-model precedence over the state tour with measured start minutes (stage 3b, opt-in, default bit-identical: model digest 410ec761aa0cd98f / 4e03525584de126b unchanged); tests/test_bom_explosion.py + test_bom_linked.py + test_bom_window.py + test_bom_precedence.py; SET1 mapped and measured 2026-12-01: stage 3a found 5 cross-line timing findings (physically impossible same-day produce+consume mixes); stage 3b enforces order and rejects those mixes - SET1 then honestly reports 3 chunks (6000 units) unproducible inside the 5-day window instead of fake-producing them; intermediate lead time in the bucket plan (stage 3c, opt-in bom_lead_days, default 0 bit-identical) BUILT 2026-12-01: SET1 re-measured with lead 1 = zero problems, zero BOM findings, no unproduced chunks (lead 0 on the same code: 3 chunks / 6000 units honestly unproducible); SET2-5 mapping next | Preactor, CyberPlan, Makkook |
| F4 | Per-demand lateness cause ("why late") in the shipped plan | BUILT 2026-12-01: plan_to_dict now carries a per-demand report (covered day, late days, measured reason) for every demand (cockpit/api.py demand_reports, tests/test_cockpit_demands.py); reasons are measured facts, choice causes not claimed | Infor, Makkook |
| F5 | Campaign grouping and maintenance windows | ASSESSED 2026-12-01: no measured need - the tablets dataset carries no campaign or maintenance fields (9 sheets checked), no SET instance has a capacity downtime window, and no owner requirement exists; building campaign grouping or maintenance windows now would be an unmeasured feature. Rebuild the case when data with campaigns/downtime appears | Makkook, Preactor |
| F6 | Alternative resources / per-machine rates | PER-MACHINE CAPACITY BUILT 2026-12-01 (opt-in cap_min_by_line at every level: bucket MILP, chunking, exact day CP-SAT, validator; default None bit-identical, digests 410ec761aa0cd98f / 4e03525584de126b unchanged; unknown line names rejected; tests/test_per_line_capacity.py). Measured need: SET2 and SET5 tablet mapping failed because per-machine capacities differ. Per-line RATES still not modelled (one rate per SKU, measured W7): no measured need yet | Preactor, Asprova, Plex |
| F7 | MRP/CRP missing-materials explosion per order | BUILT 2026-12-01: read-only mrp_shortage() over a committed bucket plan (rolling/mrp_shortage.py, tests/test_mrp_shortage.py): per-order explosion through the multi-level BOM with shared-pool netting (stock + planned production, FIFO lots, orders in due-day then name order), committed consumption exploded at the production day, projected needs behind a shortage exploded at the need day, raw = missing purchase / product+intermediate = missing planned production, minutes = missing/rate (a load figure, not a re-plan); same-day explosion and other bom_explosion limits inherited and stated | CyberPlan, Plex |
Not ranked here (owner exclusions or earlier decisions): planner UI and ERP/MES connectors (G9, owner will handle the website), stochastic planning (G10, no measured need), GPU paths (no GPU on free runners).

### 18.5 We have, they do not evidence (measured on our side)
- Status, nodes, gap and bound published on every MIP row, plus an independent validator and a second raw-data checker on plans. In the bounded search above, no competitor page was found publishing a per-plan gap or bound (SAP documents a solver tolerance; Quintiq documents time-limit behaviour; the other pages read publish nothing on this). Bounded-search finding, not a general claim.
- A public repo with reproducible runs, pinned versions and a merged verification gate for solve-path changes (docs/SYNTHETIC-GATE.md).
- Published limits and failure modes (UNKNOWN states, time-limit rows, 82 typing suppressions counted).
- This says nothing about their engines' strength (section 17.3 rule stands): absence of public evidence is not evidence of absence.
