"""Write FAKE ERP/MES sample files from a synthetic plant (for tests and docs)."""

from __future__ import annotations

import csv
from pathlib import Path


def _w(path: Path, header: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def write_fake_samples(factory, directory: str | Path) -> list[str]:
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    f = factory
    skus = sorted({m.item for op in f.operations for m in op.materials if m.quantity > 0})
    _w(d / "erp_materials.csv", ["MATERIAL_NO", "DESCRIPTION", "UOM", "STD_COST"],
       [[i.name, i.description, i.unit, i.cost] for i in f.items if i.name in set(skus)])
    _w(d / "erp_sales_orders.csv", ["SO_NO", "MATERIAL_NO", "SITE", "DUE_DATE", "ORDER_QTY", "PRIO"],
       [[x.name, x.item, x.location or "", x.due.date().isoformat(), x.quantity, x.priority]
        for x in sorted(f.demands, key=lambda x: (x.due, x.name))])
    _w(d / "erp_stock.csv", ["MATERIAL_NO", "SITE", "ON_HAND_QTY", "SAFETY_QTY"],
       [[b.item, b.location, b.onhand, b.minimum] for b in f.buffers if b.item in set(skus)])
    _w(d / "mes_work_centers.csv", ["WORK_CENTER", "SITE", "EFFICIENCY", "CHANGEOVER_GROUP"],
       [[r.name, r.location, r.efficiency, r.setup_matrix] for r in f.resources])
    _w(d / "mes_changeovers.csv", ["CHANGEOVER_GROUP", "FROM_CLASS", "TO_CLASS", "MINUTES"],
       [[m.name, r.from_setup, r.to_setup, r.duration.total_seconds() / 60.0]
        for m in f.setup_matrices for r in m.rules])
    rows = []
    for op in f.operations:
        item = next((m.item for m in op.materials if m.quantity > 0), None)
        if item is None:
            continue
        for ld in op.loads:
            rows.append([item, ld.resource, op.duration_per.total_seconds() / 60.0,
                         ld.setup or "", op.location or ""])
    _w(d / "mes_routings.csv", ["MATERIAL_NO", "WORK_CENTER", "MIN_PER_UNIT", "SETUP_CLASS", "SITE"], rows)
    (d / "README.txt").write_text(
        "FAKE sample ERP/MES export. Generated from a SYNTHETIC plant (seeded generator).\n"
        "Column names are invented generic names, not any vendor's real field names.\n"
        "Raw-material consumption and BOM are not part of this sample.\n"
        "Never run against a live system.\n")
    return sorted(p.name for p in d.iterdir())


def write_fake_extra_samples(factory, directory: str | Path) -> list[str]:
    """FAKE SCADA/CRM/purchasing sample files (validated only; no engine function reads them)."""
    from datetime import datetime, timedelta
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    t0 = min((x.due for x in factory.demands), default=datetime(2026, 12, 1)) - timedelta(days=3)
    lines = [r.name for r in factory.resources]
    ev = []
    for i, ln in enumerate(lines):
        ev += [[(t0 + timedelta(hours=8 * i)).isoformat(), ln, "RUN"],
               [(t0 + timedelta(hours=8 * i + 5)).isoformat(), ln, "STOP"],
               [(t0 + timedelta(hours=8 * i + 6)).isoformat(), ln, "RUN"]]
    _w(d / "scada_line_events.csv", ["TS", "WORK_CENTER", "EVENT"], ev)
    _w(d / "scada_tag_readings.csv", ["TS", "TAG", "VALUE", "UNIT"],
       [[(t0 + timedelta(minutes=15 * k)).isoformat(), f"{lines[0]}.TEMP" if lines else "TAG", 70 + k % 5, "C"] for k in range(8)])
    skus = sorted({m.item for op in factory.operations for m in op.materials if m.quantity > 0})[:3]
    _w(d / "crm_opportunities.csv", ["OPP_NO", "ACCOUNT", "MATERIAL_NO", "EXPECTED_QTY", "EXPECTED_DATE", "STAGE", "PROBABILITY"],
       [[f"OPP-{i:03d}", f"ACCOUNT-{i}", s, 1000 * (i + 1), (t0 + timedelta(days=10 + i)).date().isoformat(), "QUOTE", 0.3 + 0.1 * i]
        for i, s in enumerate(skus)])
    _w(d / "erp_purchase_orders.csv", ["PO_NO", "MATERIAL_NO", "QTY", "ETA"],
       [[f"PO-{i:03d}", f"RAW-{i:02d}", 5000, (t0 + timedelta(days=2 + i)).date().isoformat()] for i in range(3)])
    return sorted(p.name for p in d.iterdir())
