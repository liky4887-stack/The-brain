# Reference material and honesty note

The user supplied a reading list as TITLES ONLY (docs/notes-01); books are
arriving as he sends them, and each one is distilled into a skill plus
reusable code before it is relied on.

Distilled skills derived from these books are versioned in docs/skills/ so
they survive as part of the project record.

Available to the build (full text provided by the user):
- Williams, Model Building in Mathematical Programming, 5th ed. (Wiley
  2013). Received 2026-11-25, read in two passes (full structure, then a
  deep read of ch.2, 3, 6, 9, 10). Distilled into the modeling patterns in
  packages/brain-core/brain_core/modeling/patterns.py - indicator links,
  fixed charges, soft constraints, disjunctions, minimax, disaggregation,
  symmetry breaking - each brute-force-verified in
  tests/test_modeling_patterns.py. Its formulation-strength rules (realistic
  big-M, disaggregate over aggregate, kill symmetry) are the standard every
  future model in this repo is held to.

- Li, Optimization Modeling for Supply Chain Applications (World
  Scientific). Received 2026-11-25, read in two passes (full structure,
  then deep read of ch.2, 3, 6, 8, 11 with structure review of 4, 7,
  12-14). Distilled into docs/skills/li-supply-chain-optimization.md.
  Its linear-ordering scheduling formulation (ch.11.2.3), generalized to
  weighted tardiness, is implemented as an independent second solver in
  packages/brain-core/brain_core/solvers/ordering_solver.py;
  tests/test_ordering_solver.py cross-validates it against the interval
  formulation AND the exhaustive baseline on every example and exhaustive
  golden scenario - three independent routes, one optimum.

Still titles only: Bertsimas & Tsitsiklis; Wolsey; Chen/Batson/Dang;
Apt; the CP Handbook; the CPAIOR volume; MO-Book.

Used instead, all public and lawful:
- Google OR-Tools documentation and examples (developers.google.com/
  optimization), specifically the CP-SAT scheduling guide (interval
  variables, AddNoOverlap, integer-only coefficients).
- The CP-SAT Primer, Dominik Krupke (d-krupke.github.io/cpsat-primer,
  public).
- Pyomo and HiGHS documentation (for the later MILP adapter).
- The user's own six research documents (docs/plan-beating-dios.txt,
  docs/notes-0*.txt), whose performance claims are treated as directional
  until verified against primary sources.

Every formulation decision in code cites the source it came from in a
header comment. Where a book is still titles-only, public docs are used and
flagged at the point of use instead of being silently borrowed.

- Bertsimas & Tsitsiklis, Introduction to Linear Optimization (Athena
  Scientific). Received 2026-11-25 as a 301-page scan without a text
  layer. Chapters 10-12 (IP formulations, IP methods, the art in linear
  optimization) read via OCR in two passes; per the user's instruction the
  OCR was verified against rendered page images before anything was relied
  on (Theorem 10.1, Theorem 12.1 WSPT, Theorem 12.2 separation, the 12.5
  job shop LP (12.4), the TSP dynamic program (11.3) - all confirmed;
  inline formula OCR is imperfect, so only image-verified content is
  cited). Chapters 1-9 identified from the TOC but not OCR'd. Distilled
  into docs/skills/bertsimas-linear-optimization.md. The single-machine
  results are implemented in
  packages/brain-core/brain_core/scheduling/single_machine.py and
  brute-force-validated in tests/test_single_machine.py (WSPT vs all
  permutations; separation vs all subsets).

- Wolsey, Integer Programming, 2nd ed. (Wiley 2021). Received 2026-11-25
  as a 360-page digital PDF (text layer intact, no OCR needed). Read in
  two passes: full structure, then deep read of ch.1, 5.2, 14.3-14.4 with
  ch.7-9 read for the reformulation method. Distilled into
  docs/skills/wolsey-integer-programming.md. The Wagner-Whitin
  uncapacitated lot-sizing DP (sec. 5.2) is implemented in
  packages/brain-core/brain_core/lotsizing/uls.py and validated in
  tests/test_uls.py against brute-force enumeration of all setup sets
  (which caught and fixed a zero-demand-period edge case the plain
  recursion mishandles). Chapters not deep-read are marked as such in the
  skill; their details are not cited anywhere in code.

- Handbook of Constraint Programming (Rossi, van Beek, Walsh eds.,
  Elsevier 2006). Received 2026-11-25 as a 969-page digital PDF (text
  layer intact). Read in two passes: full structure, then deep read of
  ch.22 (Constraint-Based Scheduling and Planning, Baptiste/Laborie/
  Le Pape/Nuijten). Distilled into
  docs/skills/handbook-constraint-programming.md. Disjunctive propagation
  and cubic edge-finding (sec. 22.3.1) are implemented in
  packages/brain-core/brain_core/propagation/edge_finding.py and
  soundness-tested against brute-force permutation search in
  tests/test_edge_finding.py - the brute force caught a min/max extremum
  bug before merge. Not-first/not-last, timetable and energy reasoning
  ARE implemented (propagation/edge_finding.py, timetable.py, energy.py,
  soundness-tested in tests/test_edge_finding.py); the BOOKS.md entry was
  stale, corrected 2026-12-08.

- Pinedo, Planning and Scheduling in Manufacturing and Services
  (Springer). Received 2026-11-25 as a 499-page digital PDF (text layer
  intact). Read in two passes: full structure (3 parts, 12 chapters),
  then deep read of ch.4.2 (CPM) and 5.3 (job shop disjunctive graph and
  formulation). Distilled into docs/skills/pinedo-planning-and-scheduling.md.
  Implemented in packages/brain-core/brain_core/jobshop/ (cpm.py,
  disjunctive.py), validated in tests/test_jobshop.py: Example 4.2.3
  reproduces the book's printed earliest and latest completion rows
  (precedences reconstructed and verified), CPM matches brute-force
  longest paths on 150 random DAGs, and the disjunctive-graph makespan
  matches direct simulation on all machine sequencings of Example 5.3.1.
  Shifting bottleneck (5.4) documented, not implemented.

- Hillier & Lieberman, Introduction to Operations Research, 7th ed.
  (McGraw-Hill). Received 2026-11-25 as a 1237-page digital PDF (text
  layer intact). Read in two passes: all 22 chapters mapped, then deep
  read of ch.4 (simplex) with ch.3 and 6 for framing. Distilled into
  docs/skills/hillier-introduction-to-operations-research.md. The
  two-phase primal simplex with Bland's rule (exact rational arithmetic)
  is implemented in packages/brain-core/brain_core/lp/simplex.py and
  validated in tests/test_simplex.py against brute-force vertex
  enumeration on 120 random LPs plus the locked Wyndor example - the
  brute force caught a missing negative-right-hand-side normalization
  (sec. 4.6) before merge. This gives The-brain in-house LP relaxations.
  Ch.6 (duality and sensitivity) is implemented as well:
  packages/brain-core/brain_core/lp/sensitivity.py reads shadow
  prices, reduced costs and the allowable right-hand-side /
  objective-coefficient ranges off the exact tableau (y = c_B' B^{-1}
  in Fractions). tests/test_sensitivity.py validates it by strong
  duality (gap exactly 0), by the duality-derived perturbation
  identities (z convex in b: z(b') >= z(b) + sp'(b'-b), with equality
  re-solved inside every reported range; z concave in c with the
  matching supergradient identity), and by locked Wyndor shadow prices
  (0, -3/2, -1) with hand-derived ranges. Sec. 19.3 (basic EOQ and
  EOQ with planned shortages) and sec. 19.6 (stochastic single-period
  model / critical fractile) are implemented in
  packages/brain-core/brain_core/lotsizing/eoq.py and newsvendor.py,
  validated in tests/test_eoq.py and tests/test_newsvendor.py against
  dense grid search, the equal-split identity, exact sqrt scaling,
  brute-force enumeration of every support point (exact Fractions) and
  normal-CDF feed-back on the quantile. Sec. 19.5 (stochastic
  continuous-review (R,Q) model: reorder point = expected lead-time
  demand + safety stock, service-level options) is implemented in
  packages/brain-core/brain_core/lotsizing/safety_stock.py with the
  standard normal approximation sigma_LT = sqrt(L*sigma_D^2 +
  D^2*sigma_L^2), z = Phi^-1(SL) on the newsvendor's exact erf
  bisection (flagged as standard public literature per the public-docs
  rule; the (R,Q) policy framing is the book's); validated in
  tests/test_safety_stock.py against the published lecture example
  (D=44.6, sigma=32.1, L=2, SL=0.97 -> SS ~ 85.3, ROP ~ 175), the
  Phi/quantile round trip and the exact sqrt(L) reduction at
  sigma_L = 0. Sec. 8.1's transportation formulation (min sum c_ij x_ij
  subject to supply/demand balances) is implemented in
  packages/brain-core/brain_core/network/procurement.py (multi-vendor
  allocation with shared capacity and exact capacity shadow prices
  from ch.6's sensitivity machinery), validated in
  tests/test_procurement.py: a hand-locked greedy example, cap+1
  exact re-solves confirming every price, random instances against an
  inline greedy oracle and scipy.linprog, and integral allocations on
  integer data (network matrix is totally unimodular). Ch.8's
  assignment problem is implemented from Kuhn 1955 instead (see the
  entry below), not from the book's own treatment.

- Kuhn, "The Hungarian method for the assignment problem", Naval
  Research Logistics Quarterly 2 (1955) 83-97 (with Tucker, same
  volume, 157-163), and Johnson, "Optimum production schedules", same
  journal 2 (1954) 113-119: classic open literature, used as the
  primary sources for two standing gaps. Kuhn's method (potentials,
  O(n^3 m) augmentation, exact for int/float/Fraction costs) is
  packages/brain-core/brain_core/network/assignment.py;
  tests/test_assignment.py checks 90 seeded random square and
  rectangular matrices against scipy's linear_sum_assignment, 30 small
  matrices against brute-force permutations, and the
  total == dual_value certificate on every instance (weak duality can
  only close at optimality). Johnson's rule for the two-machine flow
  shop is packages/brain-core/brain_core/jobshop/flowshop.py;
  tests/test_flowshop.py checks 60 seeded random instances (n <= 7)
  against brute-force n! enumeration plus a hand-enumerated 3-job
  example (optimum 9). The first implementation filled the M2 tail in
  selection order (10 instead of 9 on the hand example, 56 instead of
  49 on a random instance) - the brute force caught it, and the tail
  now fills from the end, which is what makes the scan equivalent to
  Johnson's partition theorem.

- Croston, "Forecasting and stock control for intermittent demands",
  Operational Research Quarterly 23(3), 1972; Syntetos & Boylan, "The
  accuracy of intermittent demand estimates", International Journal of
  Forecasting 21(2), 2005; Teunter, Syntetos & Babai, "Intermittent
  demand: Linking forecasting to inventory obsolescence", EJOR
  211(3), 2011; and Erlang, "The theory of probabilities and telephone
  conversations", Nyt Tidsskrift for Matematik B20, 1917: classic open
  literature used as primary sources (formulas cross-checked against
  multiple independent public sources during the build). Croston's
  z/p recursion, the SBA correction (1 - alpha/2) and TSB's
  per-period probability decay are
  packages/brain-core/brain_core/forecast/intermittent.py, validated
  in tests/test_intermittent.py against a hand-run worked example
  (z = 14.25, p = 3.1), the SBA identity, exact geometric decay on an
  zero tail (with Croston frozen beside it - the obsolescence defect),
  the ADI/CV^2 cut-offs (1.32/0.49) on hand-checked quadrants, and 20
  seeded random series against inline re-implementations. Erlang's
  delay formula is packages/brain-core/brain_core/staffing/erlang.py,
  validated in tests/test_erlang.py against the exact 4/9 lock
  (a=2, c=3), the c=1 identity P = utilization, an independent
  birth-death balance recursion (exact Fractions), a seeded
  discrete-event M/M/c simulation (within Monte-Carlo tolerance), and
  a brute-force minimality check on the staffing level.

- Bertsimas & Sim, "The price of robustness", Operations Research
  52(1), 2004; Haimes, Lasdon & Wismer, "On a bicriterion formulation
  of the problems of integrated system identification and system
  optimization", IEEE Trans. Systems, Man, and Cybernetics 1(3), 1971;
  and Kleywegt, Shapiro & Homem-de-Mello, "The sample average
  approximation method for stochastic discrete optimization", SIAM J.
  Optimization 12(2), 2002: classic open literature used as primary
  sources. The budget-of-uncertainty robust counterpart is
  packages/brain-core/brain_core/lp/robust.py (exact-Fraction simplex;
  validated in tests/test_robust.py against scenario-set enumeration -
  every deviation subset written as a nominal row - a direct
  worst-case re-check of the returned x, the Gamma = 0 / Gamma >= n
  endpoints (nominal / Soyster) as exact equalities, monotonicity, a
  hand-locked -16/5 example including the fractional-Gamma -32/9, and
  a lock where the robust problem is infeasible while the nominal one
  is feasible; Hypothesis property layer included). The
  epsilon-constraint sweep is packages/brain-core/brain_core/lp/
  epsilon.py (validated against the vertex-enumeration brute force in
  tests/test_simplex.py, a locked front, and a weighted-sum
  supported-point cross-check). Two-stage SAA is
  packages/brain-core/brain_core/stochastic/saa.py (validated by the
  T = 0 split identity locked at objective 4, exact recomputation
  from the returned vectors, scipy.linprog cross-checks on coupled
  instances, and the normal-approximation CI formula).

- Ahuja, Magnanti & Orlin, Network Flows: Theory, Algorithms, and
  Applications (Prentice Hall 1993). Received 2026-11-25 as an 863-page
  scan with a CVISION OCR text layer. Per the OCR gate, the algorithm
  pages relied on (Figure 6.17 labeling, Figure 9.9 successive shortest
  path, Theorems 6.3-6.5, Lemmas 9.11-9.12) were verified against the
  rendered page images. Read in two passes: structure, then deep read of
  ch.6.5 and 9.7. Distilled into docs/skills/ahuja-network-flows.md.
  Implemented in packages/brain-core/brain_core/network/flows.py:
  max_flow (labeling/Edmonds-Karp) and min_cost_flow (successive shortest
  paths with potentials). tests/test_flows.py uses the max-flow min-cut
  theorem itself as oracle (brute-force cuts over all subsets) and the
  repo's own simplex solver as an independent oracle for min-cost flow;
  the cross-check caught that SSP silently mis-optimizes negative-cost
  instances (outside the book's ch.9 nonnegativity assumption), so they
  are now rejected loudly. Cycle-canceling documented, not implemented.

- Vanderbei, Linear Programming: Foundations and Extensions, 2nd ed.
  (Springer 2001). Received 2026-11-25 as a 466-page pdfTeX digital PDF
  (no OCR gate needed). Read in two passes: structure, then deep read of
  ch.16 (central path) and ch.17 (path-following method, Figure 17.1,
  eqs 17.1-17.6). Distilled into
  docs/skills/vanderbei-linear-programming.md. Implemented in
  packages/brain-core/brain_core/lp/interior_point.py: solve_lp_ipm, a
  primal-dual infeasible-start path-following method with block-
  eliminated KKT Newton steps (delta=0.1, step margin 0.9). Honest
  scope: floats, near-optimal solutions on feasible+bounded instances
  only, no infeasibility/unboundedness certificates (simplex keeps that
  job). tests/test_interior_point.py locks Wyndor (Z=36 at (2,6)) and
  cross-checks 60 random feasible+bounded LPs against the exact simplex
  within 1e-4. A sign error in the eliminated KKT block (-Y^-1 W, not
  +Y^-1 W) was caught by numerically comparing the reduced system
  against the full 4-block Newton system before merge.

Five interior-point papers received together 2026-11-25 (all digital
text, no OCR gate needed; each read twice):

- Potra & Wright, "Interior-Point Methods" (J. Comput. Appl. Math.
  124, 2000). LP path-following survey; Mehrotra's predictor-corrector
  and the LCP/QP extensions. Distilled into
  docs/skills/potra-wright-interior-point-methods.md. Implemented from
  sec. 3 (problem 3.18): packages/brain-core/brain_core/qp/
  interior_point.py, solve_qp_ipm - infeasible-start primal-dual
  path-following for min (1/2)x'Qx + c'x s.t. Ax=b, x>=0, Q psd, with
  the QP rule of one step length for all variables.
  tests/test_qp_ipm.py locks two known-solution QPs, cross-checks 40
  random PSD QPs against an independent active-set enumeration oracle,
  and 20 Q=0 cases against the exact simplex.
- Wright, Primal-Dual Interior-Point Methods (SIAM 1997). Received
  2026-11-26 (re-sent by the user after being dropped earlier on
  2026-11-25); read targeted: ch.1 framework, ch.9 infeasibility
  detection, ch.10 Mehrotra predictor-corrector, ch.11 implementation.
  Distilled into docs/skills/wright-primal-dual-ipm.md. Implemented
  from ch.10: packages/brain-core/brain_core/lp/interior_point.py,
  solve_lp_ipm_mpc - Mehrotra predictor-corrector with adaptive
  centering sigma=(mu_aff/mu)^3, second-order correction, separate
  primal/dual step lengths, ch.11 least-squares cold start and
  relative termination, ch.9 blowup infeasibility diagnostic (never a
  certificate). Exported from brain_core.lp. Measured against the
  existing fixed-centering solver on the shared seeded 60-LP set:
  strictly fewer iterations on every instance (mean 8.07 vs 19.22),
  same optima as the exact simplex; tests/test_interior_point.py
  asserts per-instance dominance of MPC, the aggregate cold-start
  gain, mixed senses/== rows, and ill-scaled termination. CG master LP solver decision:
  dual simplex kept (ch.11 hot-start analysis + measured one-shot A/B,
  see the skill file).
- Wright, "Interior-Point Methods" (Simons Institute slides, 2017).
  Theory orientation: N2 neighborhoods, short/long-step path-following,
  Mizuno-Todd-Ye predictor-corrector, potential reduction. Distilled
  into docs/skills/wright-ipm-simons-slides.md. Nothing new implemented
  (MTY needs a strictly feasible start; our solvers are
  infeasible-start).
- Wright, "Recent Developments in Interior-Point Methods" (chapter,
  ~2001). Second-source corroboration of the same framework plus
  structure-exploiting linear algebra and the IPM-vs-simplex
  warm-start tradeoff (matters for future MIP work). Distilled into
  docs/skills/wright-recent-developments-ipm.md. Nothing implemented.
- Nesterov & Todd, "Primal-Dual Interior-Point Methods for Self-Scaled
  Cones" (SIAM J. Optim. 8, 1998). Theory of symmetric/self-scaled
  cones: the unique scaling point, the NT direction, symmetric
  primal-dual path-following for LP/QCQP/SDP. Distilled into
  docs/skills/nesterov-todd-self-scaled-cones.md. Documented, not
  implemented (conic linear algebra is out of current scope).
- Gould, Orban, Sartenaer & Toint, "Superlinear convergence of
  primal-dual interior point algorithms for nonlinear programming"
  (RAL-TR-2000-014). Algorithm 4.1: outer barrier-parameter decrease
  with an inner primal-dual Newton minimization under forcing
  conditions; componentwise Q-superlinear, arbitrarily close to
  quadratic. Distilled into docs/skills/gould-superlinear-ipm-nlp.md.
  Implemented as packages/brain-core/brain_core/nlp/interior_point.py,
  solve_nlp_ipm: min f(x) s.t. Ax=b, c(x)>=0 with user-supplied
  gradients/Hessians, eps = 0.1 mu forcing, mu <- mu^1.5. Honest
  scope: local method, needs a strictly feasible start (violations
  raise loudly), no global machinery or infeasibility detection.
  tests/test_nlp_ipm.py locks three convex problems with known optima,
  cross-checks 15 quadratic objectives against solve_qp_ipm, verifies
  full KKT residuals, and checks the loud infeasible-start rejection.

Three more interior-point papers received together 2026-11-25 (all
digital text, no OCR gate needed; each read twice):

- Alizadeh, Haeberly & Overton, "Primal-Dual Interior-Point Methods
  for Semidefinite Programming: Convergence Rates, Stability and
  Numerical Results" (SIAM J. Optim. 8(3), 1998). Distilled into
  docs/skills/alizadeh-haeberly-overton-sdp.md. Implemented from sec. 2
  and 7: packages/brain-core/brain_core/sdp/interior_point.py,
  solve_sdp_ipm - the paper's recommended XZ+ZX method with Mehrotra
  predictor-corrector (sigma from (7.1), exponent 3): min C.X s.t.
  Ak.X = bk, X psd. Newton via the Schur complement (2.12)-(2.16) with
  Lyapunov solves in the eigenbasis of Z; step bounds (2.18)-(2.19)
  from Cholesky + Jacobi eigenvalues (pure Python, no numpy). The
  paper's sec. 4-5 conditioning analysis drove the stopping rule:
  relative duality gap, with a numerically-zero boundary eigenvalue
  treated as the float limit rather than a hard failure.
  tests/test_sdp_ipm.py: locked rank-one 2x2 optimum; 15 planted
  strictly complementary KKT points (optimal by convexity; worst
  relative objective error 4.8e-7); diagonal SDP = LP vs the exact
  simplex; MAXCUT relaxation vs brute-force cuts; full KKT residual
  checks.
- Dadush, "Primal-Dual Interior Point Methods" (PGMO Lectures, 2025).
  Distilled into docs/skills/dadush-pgmo-ipm.md. Feasible-start MTY
  predictor-corrector with convergence analysis plus straight-line
  complexity theory (strongly-polynomial LP with <=2 variables per
  inequality; exponential IPM lower-bound examples). Corroborates the
  LP stack; nothing new implemented (our LP solver is the
  infeasible-start variant, which the lecture's sec. 4 motivates).
- Pena, "Primal-Dual Interior-Point Methods" (CMU 10-725 slides).
  Distilled into docs/skills/pena-cmu-ipm-slides.md. Convex-NLP
  central path and Newton step - the same system our solve_nlp_ipm
  (Gould et al. Algorithm 4.1) implements; corroboration, nothing new
  implemented.
- Hürlimann, "Puzzles and Games: A Mathematical Modeling Approach"
  (6th ed., July 2025, ISBN 978-0-359-27269-3, 420 pp; digital pdfTeX
  text, no OCR needed). Distilled into docs/skills/huerlimann-puzzles-games.md.
  Implemented ten of the book's 97 worked models as
  packages/brain-core/brain_core/puzzles/ (chess.py, logic.py,
  numeric.py), all on CP-SAT: chess1 knight TOTAL domination (sec 3.1,
  every square attacked incl. occupied - the book's constraint ORs
  only attacking positions; 8x8 = 14), chess4 queen domination (sec
  3.4; 5), chess5 max non-attacking queens with full enumeration (sec
  3.5; 8 queens, 92 solutions), einstein zebra variant (sec 5.1;
  German owns the fish, full locked house-by-house assignment), alcuin
  Wolf-Goat-Cabbage time-indexed model with the book's aggregate
  right-bank cuts (sec 5.2; 7 crossings), sendmore (sec 5.9;
  9567+1085=10652), change (sec 2.27; unique 1x50c+1x25c+4x10c),
  SevenEleven via chained multiplication equalities (sec 2.28;
  {120,125,150,316}), golomb ruler (sec 5.4; G(4)=6, G(5)=11,
  G(6)=17), magicsq (sec 5.24; constant 15), sudoku binary formulation
  (sec 5.27; general solver, tested on a standard published puzzle
  since the book's givens are an image). tests/test_puzzles.py: locked
  book answers plus independent validators (board coverage, non-attack,
  all 15 Einstein rules, river safety per crossing, distinct Golomb
  distances, magic sums, sudoku row/col/block) and exhaustive
  baselines for 4x4 knight total domination and order-4 Golomb.
- Gusfield, "Integer Linear Programming in Computational and Systems
  Biology" (BCB tutorial deck, September 2019, 101 slides, adapted
  from the Cambridge UP 2019 book; digital text, no OCR needed; slide
  table typos resolved against the book's own equations, which
  reproduce its stated solutions exactly). Distilled into
  docs/skills/gusfield-ilp-computational-biology.md. Implemented:
  packages/brain-core/brain_core/ilp/idioms.py - the Part IV idioms
  (If-Then (17), Only-If (18), NOT-EQUAL (25)/(27), NAND/OR/XOR and
  implied-satisfaction composites) as CP-SAT builders with explicit
  bounds; packages/brain-core/brain_core/bio/ - species.py (the
  Species-Protection LP on the exact rational simplex: optimum
  45072/415 = 108.607, book rounds up to 108.7; both what-if variants
  locked: max X_B = 0.00296 under cost <= 108.7, cost 111.7 under
  X_B >= 0.1), networks.py (max clique, near-clique with global or
  per-node added-edge budgets, high-density subgraph with the P/E
  formulation and scaled exact density), rna.py (maximum nested
  complementary pairing with min-distance, AU/CG weights, and the
  stacked-quartet extension (30)-(31)). tests/test_gusfield_bio.py:
  locked book instances, brute-force maximum-clique baseline on 155
  sampled 6-node graphs, Nussinov DP as an independent oracle for RNA
  folding, and universal truth-table checks for every idiom (all
  assignments enumerated, logic checked on each).
- Fischetti, "Introduction to Mathematical Optimization" (5th English
  ed., September 2019, Kindle Direct Publishing, 232 pp; digital
  pdfTeX text, no OCR needed). Distilled into
  docs/skills/fischetti-mathematical-optimization.md. The book's
  signature topic is branch-and-cut; implemented in
  packages/brain-core/brain_core/ilp/: cutting_planes.py (Gomory's
  fractional cuts (6.4) from the optimal tableau - lp/simplex.py
  extended to return the exact tableau and basis; cuts appended with
  their own surplus variables, re-solved exactly), branch_and_bound.py
  (branching on the most-fractional variable, the book's three
  fathoming criteria, integer-cost ceil strengthening, best-bound and
  DFS node selection, all in exact Fraction arithmetic), tsp.py (DFJ
  model (8.2) with lazy subtour elimination: the assignment
  relaxation solved integrally by CP-SAT, violated sets read off the
  integer solution directly). Locked on the book's sec. 6.3 Example 1
  (relaxation z = -3/2, two Gomory cuts to (1,1), z = -1; B&B needs
  5 nodes because the x2<=1 child's LP optimum is the fractional
  vertex (2/3,1)) and a hand-checked 5-city TSP (optimum 67).
  tests/test_fischetti_bc.py: random small ILPs against box-exact
  brute force, Gomory-vs-B&B agreement, random 6/7-city TSP against
  permutation brute force. 8 tests.

## 16. The CP-SAT Primer — Krupke et al. (CC-BY 4.0)

Using and understanding Google's CP-SAT solver: constraint vocabulary
(circuit, no_overlap, reservoir, automaton), parameters, hints/warm
starts, assumptions and unsat cores, coding patterns.
Skill: `docs/skills/cpsat-primer.md`. Code: `brain_core/solvers/cpsat_tools.py`
(hints, hint-feasibility checks, minimal infeasibility cores by deletion
filtering). 5 tests in `tests/test_cpsat_tools.py`, incl. the primer's own
unsat-core example locked. Two real API traps documented (cross-model
expression binding; missing get_variable_from_index in ortools 9.15).

## 17. Principles of Constraint Programming — Apt (2003)

The CP framework: domain reduction rules (LINEAR INEQUALITY 1, LINEAR
EQUALITY), bounds consistency, consistency ladder, MAC search,
heuristics, branch and bound with propagation.
Skill: `docs/skills/apt-principles-of-cp.md`. Code: `brain_core/csp/bounds.py`
(exact-Fraction propagation to fixpoint + MAC). Tests: book examples locked
(Fig. 6.3-6.4, SEND+MORE=MONEY), 20 random systems vs brute force.

## 18. Pyomo — Optimization Modeling in Python, 3rd ed. — Hart et al. (2020)

Open-access edition (SAND2020-13991B). Modeling components, blocks,
persistent solvers, sparse index sets, lot-sizing with backlogging.
Skill: `docs/skills/pyomo-book.md`. Code: `brain_core/lotsizing/uls_backlog.py`
(exact uncapacitated DP + honest capacitated CP-SAT path). Tests: book
Table 8.1 cross-validated vs independent HiGHS MIP, 12-case fuzz DP vs
CP-SAT, agreement with Wagner-Whitin when backlogging priced out.
