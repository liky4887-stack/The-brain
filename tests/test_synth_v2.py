"""SYNTHETIC v2 company (invented). Generator determinism, clean ingest, audit/engine agreement, and
the explain_late cumulative-lateness reproduction (compares with the stdlib-only audit)."""
import datetime as dt
import re
from pathlib import Path

import benchmarks.synth_v2_gen as G
from benchmarks.synth_v2_audit import audit


def test_generator_is_deterministic(tmp_path):
    a = G.write_company(tmp_path / "a", 11, 0.8)
    b = G.write_company(tmp_path / "b", 11, 0.8)
    c = G.write_company(tmp_path / "c", 12, 0.8)
    assert a == b and a != c


def test_ingest_is_clean(tmp_path):
    from brain_core.ingest.csv_io import load_csvs
    G.write_company(tmp_path, 11, 0.8)
    rep = load_csvs(tmp_path)
    assert rep.factory is not None and not rep.findings and rep.rows_read == rep.rows_kept


def _factory(tmp_path):
    from brain_core.ingest.csv_io import load_csvs
    G.write_company(tmp_path, 11, 0.8)
    return load_csvs(tmp_path).factory


def test_explain_late_matches_independent_cumulative_audit(tmp_path):
    """Plan produces only the first order's quantity of a multi-order SKU. The audit (cumulative, FIFO)
    flags every later order; explain_late must report the same order lines and units."""
    from brain_core.explain.why import explain_late
    from brain_core.rolling.two_level import LotAssignment, WindowPlan
    fac = _factory(tmp_path)
    sku = "SHAFT-20"
    ds = sorted((d for d in fac.demands if d.item == sku), key=lambda d: d.due)
    assert len(ds) >= 2
    lots = [LotAssignment("CNC1", 0, sku, ds[0].quantity, 0, 0.0)]
    plan = WindowPlan(G.START, G.DAYS, lots, None, "frozen")
    a = audit(tmp_path, [{"line": "CNC1", "day": 0, "sku": sku, "qty": ds[0].quantity, "seq_pos": 0}], G.START, G.DAYS)
    expected = {r["order"]: r["short_units"] for r in a["late_order_lines"] if r["sku"] == sku}
    got = {}
    for line in explain_late(fac, plan, G.CAP_MIN):
        m = re.search(r"\((ORD-[^)]+)\).* - (\d+) late", line)
        if m and m.group(1).startswith(f"ORD-{sku}-"):
            got[m.group(1)] = float(m.group(2))
    assert {k: round(v) for k, v in expected.items()} == got
