# Book check 2026-12-07 - remaining Stage 0 reading list vs the code

Scope (owner instruction 12:41 PM): read the remaining books as far as available and check the code against them. Reading and checking only; no code changed.

## Availability (measured)

- CP-SAT Primer (Krupke, free online): READ - chapters modelling, advanced modelling, parameters, search core, lns, test-driven optimization, coding patterns (source: github.com/d-krupke/cpsat-primer, main branch, fetched 2026-12-07).
- Chen/Batson/Dang, Applied Integer Programming (Wiley 2010): NOT AVAILABLE - commercial book; the only free copies found are pirate sites (sciarium), not used. OPEN.
- Apt, Principles of Constraint Programming (Cambridge 2003): NOT READ - only via Internet Archive controlled lending, which needs an account; no account creation per standing rules. OPEN.
- Pyomo book (Springer): NOT AVAILABLE free; the repo's own plan (docs/BOOKS.md line 41) lists "Pyomo and HiGHS documentation (for the later MILP adapter)" - the online docs cover it. PARTIAL (docs, not the book).
- Wright, Primal-Dual IPM (SIAM 1997) full PDF: STILL MISSING from the owner (previously recorded). OPEN - not guessed.

## CP-SAT Primer vs the code (what matches, what differs)

Matches (measured in the code):
- Time limits set on every solve (`max_time_in_seconds` in two_level.py, solvers/, jobshop, staffing, lotsizing) - primer: always set one in production.
- Status checked after solve and statuses surfaced raw (`window_status_raw`) - primer: always check status before using a solution.
- Independent validation of returned plans (validator) matches the primer's "solver-agnostic validation" chapter; locked golden scenarios match its test-driven approach.
- Hints exist (`cpsat_tools.add_hint`, used in two_level.py line 879) matching the primer's warm-start guidance.

Differs / findings (recorded, NOT changed - no solver/default/weight changes per standing rules):
1. Portfolio + wall-clock limits mean CP-SAT results can vary run to run under identical inputs. The primer pins determinism to `num_workers=1` with a single subsolver. The engine sets workers/seed only in jobshop/cpsat_solver.py. MEASURED CONSISTENCY: the 2026-12-07 CLM drift diagnostic found same-tree repeats differing on 4 of 5 instances - exactly the behavior the primer describes. This corroborates "nondeterminism, not code drift" for the tablets/car-seats equivalence work. Recorded as a finding; changing worker settings is a defaults change and needs the owner.
2. The day-sequencing model (rolling/two_level.py) hand-codes state transitions with booleans + only_enforce_if. The primer's automaton constraint (add_automaton) covers state machines natively. Candidate simplification only; no change made.
3. only_enforce_if reification is used heavily (two_level.py); primer notes it is standard practice, so this is not a defect - recorded for completeness.
4. The primer's LNS chapter is about CP-SAT's internal LNS workers; the engine's lns/bucket.py is fix-and-free on the MILP with a never-worse contract - different mechanism, no conflict.

## Not tested

No performance claim changes; no code changed; the findings above are reading notes, not measured regressions (except 1, which cites the CLM drift run).
