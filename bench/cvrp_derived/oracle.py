"""Exact CVRP oracle for the derived fixtures (no PyVRP anywhere).

Method: complete subset-TSP + set-partition DP.
  1. For every customer subset S with total demand <= capacity, the
     cheapest route depot -> visit all of S -> depot is computed by
     Held-Karp DP (O(2^K * K^2)); parent pointers keep one optimal
     visit order per subset.
  2. A set-partition DP over subsets picks the cheapest family of
     feasible routes covering every customer exactly once
     (O(3^K)); parent pointers reconstruct the certificate.

This covers every feasible solution, including optima where a given
customer sits in the interior of its route - the earlier fixed-first
giant-tour split missed exactly those (independent review, 2026-12-16;
regression locked in tests/test_cvrp_derived.py).

Distances are EUC_2D rounded to nearest integer - exactly
brain_core.routing.dist_matrix. Practical ceiling MAX_K = 12
(~2-5 s); the fixtures use K <= 10.

exact_cvrp returns (optimum, routes) and validates its own certificate
before returning (partition, capacity, cost attainment) - a broken
certificate raises instead of leaking an invalid result.
"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

MAX_K = 12


def dist_nint(pts: Sequence[Tuple[float, float]]) -> List[List[int]]:
    """EUC_2D rounded to nearest integer (TSPLIB convention)."""
    return [[int(math.hypot(a[0] - b[0], a[1] - b[1]) + 0.5) for b in pts]
            for a in pts]


def route_cost(D: Sequence[Sequence[int]], r: Sequence[int]) -> int:
    if not r:
        return 0
    c = D[0][r[0]] + D[r[-1]][0]
    for a, b in zip(r, r[1:]):
        c += D[a][b]
    return c


def validate_routes(n_customers: int, capacity: float, demands, D,
                    routes, reported_cost) -> list:
    """Independent output guard: partition, capacity, cost recomputation.

    Returns a list of problems; [] means valid.
    """
    problems = []
    expected = list(range(1, n_customers + 1))
    flat = [c for r in routes for c in r]
    if sorted(flat) != expected:
        problems.append(
            f"customers not served exactly once: missing="
            f"{sorted(set(expected) - set(flat))[:5]} duplicated="
            f"{sorted({c for c in flat if flat.count(c) > 1})[:5]}")
    for ri, r in enumerate(routes):
        load = sum(demands[c] for c in r)
        if load > capacity + 1e-9:
            problems.append(f"route {ri} load {load} > capacity {capacity}")
    cost = sum(route_cost(D, r) for r in routes)
    if cost != reported_cost:
        problems.append(f"reported cost {reported_cost} != recomputed {cost}")
    return problems


def _subset_routes(D, dem, capacity, K):
    """Held-Karp over capacity-feasible subsets.

    Returns dict s -> (cost, order) where order is one cheapest visit
    order of the subset as customer indices 1..K (depot is 0).
    """
    out = {}
    # hk[(s, j)]: cheapest path depot -> visit s -> end at j (j in s)
    hk = {}
    par = {}
    for s in range(1, 1 << K):
        load = sum(dem[i] for i in range(K) if s >> i & 1)
        if load > capacity:
            continue
        members = [i for i in range(K) if s >> i & 1]
        for j in members:
            if s == (1 << j):
                hk[(s, j)] = D[0][j + 1]
                par[(s, j)] = None
            else:
                prev = s ^ (1 << j)
                best = None
                for k in members:
                    if k == j or (prev, k) not in hk:
                        continue
                    c = hk[(prev, k)] + D[k + 1][j + 1]
                    if best is None or c < best:
                        best = c
                        par[(s, j)] = k
                hk[(s, j)] = best
        best_cost = None
        best_j = None
        for j in members:
            if hk[(s, j)] is None:
                continue
            c = hk[(s, j)] + D[j + 1][0]
            if best_cost is None or c < best_cost:
                best_cost, best_j = c, j
        # reconstruct visit order
        order = []
        s_cur, j_cur = s, best_j
        while j_cur is not None:
            order.append(j_cur + 1)
            k = par[(s_cur, j_cur)]
            s_cur = s_cur ^ (1 << j_cur)
            j_cur = k
        order.reverse()
        out[s] = (best_cost, order)
    return out


def exact_cvrp(coords, demands, capacity) -> Tuple[int, List[List[int]]]:
    """Proven optimum and one optimal route set for a tiny CVRP.

    coords[0] is the depot, demands[0] = 0. Raises ValueError outside
    the declared domain (K > MAX_K, negative demands/capacity) and
    AssertionError if its own certificate fails validation.
    """
    K = len(coords) - 1
    if K < 1:
        raise ValueError("need at least one customer")
    if K > MAX_K:
        raise ValueError(f"K={K} beyond the exact-DP ceiling {MAX_K}")
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    if any(d < 0 for d in demands):
        raise ValueError("demands must be non-negative")
    if any(d > capacity for d in demands[1:]):
        raise ValueError("a demand exceeds capacity: instance infeasible")
    D = dist_nint(coords)
    dem = list(demands[1:])
    sub = _subset_routes(D, dem, capacity, K)

    # set-partition DP over subsets
    inf = float("inf")
    full = (1 << K) - 1
    f = {0: 0}
    pick = {}
    for s in range(1, full + 1):
        best = None
        # enumerate nonempty submasks t of s that are feasible routes
        t = s
        while t:
            if t in sub:
                rest = s ^ t
                if rest in f:
                    c = f[rest] + sub[t][0]
                    if best is None or c < best:
                        best = c
                        pick[s] = t
            t = (t - 1) & s
        f[s] = best if best is not None else inf
    if f[full] == inf:
        raise AssertionError("no feasible partition found (should not happen "
                             "when every demand <= capacity)")
    routes = []
    s = full
    while s:
        t = pick[s]
        routes.append(sub[t][1])
        s ^= t
    problems = validate_routes(K, capacity, demands, D, routes, f[full])
    if problems:
        raise AssertionError(f"oracle produced an invalid certificate: {problems}")
    return f[full], routes
