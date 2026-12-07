"""B1 independent validator (spec section 4.2).

Written and committed BEFORE any B1 run. Shares no code with the engine
entry points (brain_core.solvers.cpsat_solver, brain_core.jobshop.cpsat_solver):
every check below is recomputed here from the returned plan alone.

A result FAILS if the plan is invalid or if the validator's recomputed
objective differs from the engine's reported objective (comparison is done
by the harness; the validator only recomputes).
"""
from __future__ import annotations


def validate_wt(assignments, proc, weight, due):
    """Single-machine total weighted tardiness plan.

    assignments: list of (job_index, start) as returned by the engine.
    proc/weight/due: per-job lists. Returns (valid, objective, error).
    Objective = sum_j weight[j] * max(0, start[j] + proc[j] - due[j]).
    """
    n = len(proc)
    if not (len(weight) == len(due) == n):
        return False, None, "parameter length mismatch"
    seen = set()
    segs = []
    for j, s in assignments:
        if j in seen:
            return False, None, f"job {j} scheduled twice"
        seen.add(j)
        if s < 0:
            return False, None, f"job {j} starts at negative time {s}"
        segs.append((int(s), int(s) + int(proc[j]), j))
    if len(seen) != n:
        return False, None, f"{n - len(seen)} jobs missing from the plan"
    segs.sort()
    for k in range(len(segs) - 1):
        if segs[k][1] > segs[k + 1][0]:
            return False, None, (
                f"machine overlap: job {segs[k][2]} ends {segs[k][1]} > "
                f"job {segs[k + 1][2]} starts {segs[k + 1][0]}"
            )
    objective = 0
    for s, e, j in segs:
        objective += weight[j] * max(0, e - int(due[j]))
    return True, objective, None


def validate_jsp(routes, starts):
    """Classic job-shop plan (fixed routes).

    routes: per job, ordered list of (machine, processing_time).
    starts: one start per operation, flattened in route order per job
    (the order brain_core.jobshop uses: operations()).
    Returns (valid, makespan, error).
    """
    flat = []
    for j, route in enumerate(routes):
        for pos, (m, p) in enumerate(route):
            flat.append((j, pos, m, int(p)))
    if len(starts) != len(flat):
        return False, None, f"{len(starts)} starts for {len(flat)} operations"
    for (j, pos, m, p), s in zip(flat, starts):
        if s < 0:
            return False, None, f"op ({j},{pos}) starts at negative time {s}"
    # precedence along each job's route
    idx = 0
    for j, route in enumerate(routes):
        for pos in range(len(route) - 1):
            end_k = starts[idx + pos] + int(route[pos][1])
            if end_k > starts[idx + pos + 1]:
                return False, None, (
                    f"precedence violated in job {j}: op {pos} ends {end_k} "
                    f"after op {pos + 1} starts {starts[idx + pos + 1]}"
                )
        idx += len(route)
    # no overlap per machine
    by_machine = {}
    for (j, pos, m, p), s in zip(flat, starts):
        by_machine.setdefault(m, []).append((int(s), int(s) + int(p), j, pos))
    for m, segs in by_machine.items():
        segs.sort()
        for k in range(len(segs) - 1):
            if segs[k][1] > segs[k + 1][0]:
                return False, None, (
                    f"machine {m} overlap: op ({segs[k][2]},{segs[k][3]}) ends "
                    f"{segs[k][1]} > op ({segs[k + 1][2]},{segs[k + 1][3]}) starts {segs[k + 1][0]}"
                )
    makespan = max(int(s) + int(p) for (j, pos, m, p), s in zip(flat, starts)) if flat else 0
    return True, makespan, None


def validate_atsp(n, dist, tour):
    """ATSP tour: permutation of all nodes, single cycle, recomputed cost."""
    if sorted(tour) != list(range(n)):
        return False, None, "tour is not a permutation of all nodes"
    cost = 0
    for k in range(n):
        cost += int(dist[tour[k]][tour[(k + 1) % n]])
    return True, cost, None
