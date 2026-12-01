"""ERP/MES/SCADA/CRM-shaped fake files: structure validation (SYNTHETIC)."""
import csv

import pytest

from brain_core.exchange import (SHAPES, has_errors, import_exchange, validate_exchange_dir,
                                 write_fake_extra_samples, write_fake_samples)
from brain_core.synthetic import FnbParams, generate_fnb_factory


@pytest.fixture
def d(tmp_path):
    p = generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=3, active_fraction=0.9,
                                       utilization=0.85, n_raw_materials=4, families=("DAIRY", "BAKERY")))
    write_fake_samples(p.factory, tmp_path)
    write_fake_extra_samples(p.factory, tmp_path)
    return tmp_path


def _rewrite(path, fn):
    rows = list(csv.reader(path.read_text().splitlines()))
    rows = fn(rows)
    with open(path, "w", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(rows)


def test_all_four_systems_covered_and_clean(d):
    assert {s["system"] for s in SHAPES.values()} == {"ERP", "MES", "SCADA", "CRM"}
    assert validate_exchange_dir(d) == []
    assert import_exchange(d).report.score == 100.0   # extra files do not disturb the planner import


def test_validated_only_files_are_marked_as_not_read_by_the_engine():
    assert {n for n, s in SHAPES.items() if s["use"] == "validated_only"} == {
        "erp_purchase_orders.csv", "scada_line_events.csv", "scada_tag_readings.csv", "crm_opportunities.csv"}


@pytest.mark.parametrize("fname,col,val,code", [
    ("crm_opportunities.csv", 6, "1.5", "bad_value"),
    ("crm_opportunities.csv", 5, "MAYBE", "bad_value"),
    ("scada_line_events.csv", 0, "yesterday", "bad_value"),
    ("scada_line_events.csv", 2, "EXPLODE", "bad_value"),
    ("scada_tag_readings.csv", 2, "nan", "bad_value"),
    ("erp_purchase_orders.csv", 2, "-5", "bad_value"),
])
def test_bad_values_are_rejected_with_findings(d, fname, col, val, code):
    _rewrite(d / fname, lambda r: [r[0], [*r[1][:col], val, *r[1][col + 1:]], *r[2:]])
    f = validate_exchange_dir(d)
    assert has_errors(f) and any(x.code == code and x.table == fname and x.row == 1 for x in f)


def test_missing_column_rejects_the_file_and_duplicates_and_unknown_files_are_reported(d):
    _rewrite(d / "crm_opportunities.csv", lambda r: [[c for c in r[0] if c != "PROBABILITY"], *[row[:-1] for row in r[1:]]])
    _rewrite(d / "erp_purchase_orders.csv", lambda r: [*r, r[1]])
    (d / "mystery.csv").write_text("a,b\n1,2\n")
    f = validate_exchange_dir(d)
    assert any(x.code == "missing_column" and x.table == "crm_opportunities.csv" for x in f)
    assert any(x.code == "duplicate_key" and x.table == "erp_purchase_orders.csv" for x in f)
    assert any(x.code == "unknown_file" and x.table == "mystery.csv" for x in f)
    assert has_errors(f)


def test_missing_files_are_warnings_not_errors(d):
    (d / "scada_tag_readings.csv").unlink()
    f = validate_exchange_dir(d)
    assert [x.code for x in f] == ["file_absent"] and not has_errors(f)
