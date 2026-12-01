"""Generic exchange schema with FAKE ERP/MES samples (SYNTHETIC)."""
import csv
import json

import pytest

from brain_core.exchange import (PLAN_SCHEMA, import_exchange, plan_to_exchange,
                                 validate_plan_export, work_orders_csv, write_fake_samples)
from brain_core.rolling.two_level import solve_window
from brain_core.synthetic import FnbParams, generate_fnb_factory


@pytest.fixture(scope="module")
def plant():
    return generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=3, active_fraction=0.9,
                                          utilization=0.85, n_raw_materials=4,
                                          families=("DAIRY", "BAKERY")))


def test_fake_samples_import_clean_and_match_source(tmp_path, plant):
    names = write_fake_samples(plant.factory, tmp_path)
    assert "README.txt" in names
    assert "FAKE" in (tmp_path / "README.txt").read_text()
    res = import_exchange(tmp_path)
    f = res.factory
    assert f is not None and res.report.score == 100.0
    assert res.report.findings == [] and res.exchange_findings == []
    src = plant.factory
    assert {d.name: (d.item, d.quantity, d.due) for d in f.demands} == \
           {d.name: (d.item, d.quantity, d.due) for d in src.demands}
    assert {r.name for r in f.resources} == {r.name for r in src.resources}
    assert len(f.operations) == len(src.operations)


def test_imported_factory_plans_and_exports_valid_schema(tmp_path, plant):
    write_fake_samples(plant.factory, tmp_path)
    f = import_exchange(tmp_path).factory
    hs = plant.params.horizon_start
    plan = solve_window(f, hs, 3, 1440.0, 0.15, 10.0, 3.0, seq_num_workers=1)
    exp = plan_to_exchange(f, plan, 1440.0, synthetic=True, cls={"data": "SYNTHETIC"})
    assert exp["schema"] == PLAN_SCHEMA and exp["synthetic"] is True
    assert validate_plan_export(exp) == []
    assert exp["solver"]["optimality_claim"].startswith("none")
    json.dumps(exp)
    rows = list(csv.DictReader(work_orders_csv(exp).splitlines()))
    assert len(rows) == len(exp["lots"]) and {r["DATA_LABEL"] for r in rows} == {"SYNTHETIC"}


def test_export_validation_rejects_bad_files(tmp_path, plant):
    write_fake_samples(plant.factory, tmp_path)
    f = import_exchange(tmp_path).factory
    plan = solve_window(f, plant.params.horizon_start, 3, 1440.0, 0.15, 10.0, 3.0, seq_num_workers=1)
    good = plan_to_exchange(f, plan, 1440.0, synthetic=True)
    assert validate_plan_export([]) == ["top level is not an object"]
    assert validate_plan_export({**good, "schema": "x"})
    missing = {k: v for k, v in good.items() if k != "lots"}
    assert any("missing lots" in p for p in validate_plan_export(missing))
    lots = [dict(good["lots"][0], quantity=-1)] + good["lots"][1:]
    assert any("positive" in p for p in validate_plan_export({**good, "lots": lots}))
    lots = [dict(good["lots"][0], end_min=-5)] + good["lots"][1:]
    assert any("ends before" in p for p in validate_plan_export({**good, "lots": lots}))
    lots = [{k: v for k, v in good["lots"][0].items() if k != "material"}]
    assert any("missing" in p for p in validate_plan_export({**good, "lots": lots}))


def test_bad_rows_and_missing_files_become_findings_not_silent_fixes(tmp_path, plant):
    write_fake_samples(plant.factory, tmp_path)
    p = tmp_path / "erp_sales_orders.csv"
    rows = list(csv.reader(p.read_text().splitlines()))
    rows[1][4] = "not-a-number"
    with open(p, "w", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(rows)
    (tmp_path / "erp_stock.csv").unlink()
    res = import_exchange(tmp_path)
    assert any(f.table == "demands" and f.severity == "error" for f in res.report.findings)
    assert any(f.code == "file_absent" and f.table == "erp_stock.csv" for f in res.exchange_findings)
    assert res.report.score < 100.0
    assert len(res.factory.demands) == len(plant.factory.demands) - 1
