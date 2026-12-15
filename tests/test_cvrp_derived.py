"""Derived-fixture CVRP: table provenance, exact-oracle correctness,
certificate guards, frozen-optimum re-proof, and measured PyVRP gaps.

Scope of claims: the labeled derived subsets only (OR-Library vrpnc1,
MIT-licensed, attribution in the table). Not the original full
instance, not published BKS, not a competitive benchmark. All data is
committed; no network is used anywhere in this file."""
import json
import py_compile
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DRV = ROOT / "bench" / "cvrp_derived"
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
sys.path.insert(0, str(ROOT / "bench"))


def test_scripts_compile():
    scripts = sorted(DRV.glob("*.py"))
    assert scripts
    for p in scripts:
        py_compile.compile(str(p), doraise=True, cfile=str(Path("/tmp") / (p.name + "c")))


def _table():
    return json.loads((DRV / "reference_table.json").read_text())


def test_table_provenance_and_rules():
    t = _table()
    assert "DERIVED" in t["kind"]
    assert "not a competitive benchmark" in t["kind"]
    assert "MIT" in t["attribution"] and "Christofides" in t["attribution"]
    # the MIT permission notice text itself ships with the derived data
    import re
    flat = re.sub(r"\s+", " ", t["license_text"])
    assert "Permission is hereby granted, free of charge" in flat
    assert "Copyright (c) (2010)" in flat
    assert t["source"]["md5"] == "bb599063e9b8699c28c54af6a461eae1"
    assert t["source"]["url"].startswith("http")
    assert "999999" in t["source"]["header"]  # route time non-binding
    rules = t["rules"]
    assert rules["seeds"] == [0, 1, 2]
    assert "never asserted" in rules["gap"]
    names = [f["name"] for f in t["fixtures"]]
    assert len(names) == len(set(names)) >= 3
    for f in t["fixtures"]:
        assert f["K"] == len(f["customers"]) <= 10
        assert f["capacity"] > 0
        assert all(len(c) == 3 for c in f["customers"])
        # the derivation must keep the fixtures capacity-binding
        assert sum(c[2] for c in f["customers"]) > f["capacity"]


# ---------- oracle ----------

def test_oracle_hand_cases():
    from cvrp_derived.oracle import exact_cvrp
    # unit square, capacity forces exactly 2 routes of 2; cost 6
    coords = [(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)]
    opt, routes = exact_cvrp(coords, [0, 1, 1, 1, 1], 2)
    assert opt == 6
    assert len(routes) == 2
    # one route when capacity allows all: triangle tour 1-2-3
    opt2, routes2 = exact_cvrp([(0, 0), (3, 0), (3, 4)], [0, 1, 1], 10)
    assert opt2 == 3 + 4 + 5  # 0->1 (3), 1->2 (4), 2->0 (5)
    assert len(routes2) == 1


def test_fixed_interior_regression():
    """Independent review 2026-12-16: the first fixed-first giant-tour
    oracle missed optima where customer 1 sits in the interior of its
    route. Locked case: depot (0,0); c1 (0,10), c2 (-1,10), c3 (1,10);
    capacity 3. Optimum is one route 2-1-3 (10+1+1+10 = 22) with
    customer 1 interior; every route with customer 1 as an endpoint
    costs 23, which is all the old enumeration could see."""
    from cvrp_derived.oracle import exact_cvrp
    coords = [(0, 0), (0, 10), (-1, 10), (1, 10)]
    opt, routes = exact_cvrp(coords, [0, 1, 1, 1], 3)
    assert opt == 22
    (route,) = routes
    assert route.index(1) == 1  # customer 1 interior in the certificate


def _brute_force_cvrp(coords, demands, capacity):
    """Genuinely independent check: enumerate route SETS directly
    (route containing the lowest remaining customer, any subset, any
    order, recurse) - a different decomposition from the DP oracle."""
    from itertools import combinations, permutations
    from cvrp_derived.oracle import dist_nint, route_cost
    D = dist_nint(coords)
    best = [None]

    def rec(remaining, acc):
        if not remaining:
            if best[0] is None or acc < best[0]:
                best[0] = acc
            return
        if best[0] is not None and acc >= best[0]:
            return
        first = remaining[0]
        others = remaining[1:]
        for r in range(len(others) + 1):
            for extra in combinations(others, r):
                group = [first] + list(extra)
                if sum(demands[g] for g in group) > capacity:
                    continue
                rest = [x for x in others if x not in extra]
                for perm in permutations(group):
                    rec(rest, acc + route_cost(D, perm))

    rec(list(range(1, len(coords))), 0)
    return best[0]


def test_oracle_matches_independent_brute_force():
    """60 seeded tiny instances (K <= 7): the DP oracle must equal the
    route-set brute force exactly."""
    import random
    from cvrp_derived.oracle import exact_cvrp
    rng = random.Random(20261216)
    for case in range(60):
        K = rng.randint(2, 7)
        coords = [(0.0, 0.0)] + [(rng.uniform(-8, 8), rng.uniform(-8, 8))
                                 for _ in range(K)]
        demands = [0.0] + [float(rng.randint(1, 9)) for _ in range(K)]
        cap = float(rng.randint(6, 20))
        if any(d > cap for d in demands):
            cap = max(demands)
        opt, _ = exact_cvrp(coords, demands, cap)
        brute = _brute_force_cvrp(coords, demands, cap)
        assert opt == brute, (case, K, opt, brute)


def test_oracle_rejects_bad_domain():
    from cvrp_derived.oracle import exact_cvrp
    with pytest.raises(ValueError):
        exact_cvrp([(0, 0)] * 14, [0] * 14, 10)          # K=13 beyond ceiling
    with pytest.raises(ValueError):
        exact_cvrp([(0, 0), (1, 1)], [0, 5], 3)          # demand > capacity
    with pytest.raises(ValueError):
        exact_cvrp([(0, 0), (1, 1)], [0, -1], 3)         # negative demand
    with pytest.raises(ValueError):
        exact_cvrp([(0, 0), (1, 1)], [0, 1], 0)          # zero capacity


def test_oracle_guard_rejects_invalid_outputs():
    from cvrp_derived.oracle import dist_nint, validate_routes
    coords = [(0, 0), (1, 0), (0, 1)]
    D = dist_nint(coords)
    demands = [0, 1, 1]
    assert validate_routes(2, 2, demands, D, [[1], [2]], D[0][1] * 2 + D[0][2] * 2) == []
    assert validate_routes(2, 2, demands, D, [[1, 1]], 2)   # partition broken
    assert validate_routes(2, 1, demands, D, [[1, 2]], 3)   # capacity broken
    assert validate_routes(2, 2, demands, D, [[1], [2]], 1) # cost lie


def test_frozen_optima_reproved_and_certificates_valid():
    """Re-run the exact oracle on the committed fixture data: every
    frozen optimum must be re-proven, and every frozen certificate
    route set must validate and attain it."""
    from cvrp_derived.oracle import dist_nint, exact_cvrp, validate_routes
    t = _table()
    for f in t["fixtures"]:
        coords = [tuple(f["depot"])] + [(c[0], c[1]) for c in f["customers"]]
        demands = [0.0] + [c[2] for c in f["customers"]]
        opt, routes = exact_cvrp(coords, demands, f["capacity"])
        assert opt == f["proven_optimum"], (f["name"], opt, f["proven_optimum"])
        D = dist_nint(coords)
        assert validate_routes(f["K"], f["capacity"], demands, D,
                               f["optimum_certificate_routes"],
                               f["proven_optimum"]) == []


def test_pyvrp_measured_against_proven_optima():
    """Measured gaps (never asserted as equality guarantees): the
    unmodified nint capacity-only solver, validated outputs, on the
    labeled derived fixtures only."""
    from brain_core.routing import CvrpInstance, dist_matrix, solve_cvrp
    from cvrp_derived.oracle import validate_routes
    t = _table()
    limit = t["rules"]["time_limit_s_per_seed"]
    for f in t["fixtures"]:
        inst = CvrpInstance(f["name"], float(f["capacity"]), tuple(f["depot"]),
                            [tuple(c) for c in f["customers"]])
        demands = [0.0] + [c[2] for c in f["customers"]]
        D = dist_matrix(inst)
        for seed in t["rules"]["seeds"]:
            res = solve_cvrp(inst, max_runtime_s=limit, seed=seed)
            assert validate_routes(f["K"], f["capacity"], demands, D,
                                   res.routes, res.cost) == []
            gap = (res.cost - f["proven_optimum"]) / f["proven_optimum"]
            assert res.cost >= f["proven_optimum"]  # optimum is a floor
            assert gap <= 0.05, (f["name"], seed, res.cost, f["proven_optimum"])
