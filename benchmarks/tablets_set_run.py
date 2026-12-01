"""Measured mapping attempt: SET1..SET5 of Mendeley wt4s58xwj3 v5
through the link_bom (F3) engine path. Usage:
    PYTHONPATH=packages/brain-core:. python benchmarks/tablets_set_run.py \
        data.xlsx SET1 out.json [days] [bucket_s] [seq_s] [chg]
Writes a result row with the mapping info, solve status, validator
problems (incl. BOM timing findings) and per-SKU production totals.
Measured attempt, not a benchmark claim: no comparison to any other
class or run.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "packages" / "brain-core"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.tablets_set_adapter import DEVIATIONS, build_multi  # noqa: E402
from brain_core.rolling import solve_window  # noqa: E402


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_tables(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = [str(c) for c in rows[0]]
        out[ws.title] = [dict(zip(hdr, r)) for r in rows[1:]
                         if any(c is not None for c in r)]
    return out


def main() -> int:
    path, inst, out = sys.argv[1], sys.argv[2], sys.argv[3]
    days = int(sys.argv[4]) if len(sys.argv) > 4 else 5
    bucket_s = float(sys.argv[5]) if len(sys.argv) > 5 else 60.0
    seq_s = float(sys.argv[6]) if len(sys.argv) > 6 else 10.0
    chg = float(sys.argv[7]) if len(sys.argv) > 7 else 0.15
    lead = int(sys.argv[8]) if len(sys.argv) > 8 else 0
    tables = load_tables(path)
    fac, info = build_multi(tables, inst)
    plan = solve_window(fac, info["horizon_start"], days,
                        info["cap_min_per_period"], chg,
                        bucket_time_s=bucket_s, seq_time_s=seq_s,
                        link_bom=True, bom_lead_days=lead,
                        cap_min_by_line=info["cap_min_by_line"])
    totals: dict = {}
    for a in plan.assignments:
        totals[a.sku] = totals.get(a.sku, 0.0) + a.qty
    row = {
        "instance": inst,
        "data_sha256": sha256_file(path),
        "class": {"linking_m": "v2", "weights": "50/1000/0.001",
                  "chg_allowance": chg, "days": days,
                  "bucket_time_s": bucket_s, "seq_time_s": seq_s,
                  "link_bom": True, "bom_lead_days": lead,
                  "cap_min_by_line": ("per-machine" if
                                      info["cap_min_by_line"] else
                                      "scalar")},
        "mapping": {k: v for k, v in info.items() if k != "horizon_start"},
        "status": plan.seq_status,
        "bucket_status": plan.bucket.status if plan.bucket else None,
        "bucket_objective": plan.bucket.objective if plan.bucket else None,
        "problems": plan.problems,
        "kpis": plan.kpis,
        "produced_units": totals,
        "deviations": DEVIATIONS,
    }
    Path(out).write_text(json.dumps(row, indent=2, default=str))
    print(json.dumps({"status": row["status"],
                      "bucket_status": row["bucket_status"],
                      "n_problems": len(plan.problems),
                      "produced": totals}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
