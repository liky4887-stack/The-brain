"""Canonical plan hash (reproducibility check).

The hash covers only the returned assignments (line, day, sku, qty, seq_pos),
rounded to 6 decimals and sorted. It does not cover wall time, statuses or
any solver text. Same input and same hash is a MEASURED property of the runs
that were tested (see tests/test_planlab_repro.py), not a guarantee: the
solver is not bit-reproducible run to run when a time limit ends the search.
"""

from __future__ import annotations

import hashlib
import json


def canonical_assignments(plan) -> list[list]:
    rows = [[a.line, int(a.day), a.sku, round(float(a.qty), 6), int(a.seq_pos)]
            for a in plan.assignments]
    rows.sort(key=lambda r: (r[0], r[1], r[4], r[2], r[3]))
    return rows


def plan_hash(plan) -> str:
    blob = json.dumps(canonical_assignments(plan), separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def bucket_hash(plan) -> str:
    """Hash of the bucket-level quantities (before sequencing)."""
    q = sorted((list(map(str, k)), round(float(v), 6)) for k, v in plan.bucket.qty.items())
    return json_hash(q)


def json_hash(obj) -> str:
    """Hash of any JSON-able object with sorted keys."""
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode()).hexdigest()
