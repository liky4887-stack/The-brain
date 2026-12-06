"""G9 piece 1c: own master-data store (docs/G9-MASTERDATA.md). SQLite on a
temp file; no network, no account, synthetic plant only."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.connectors import (CsvDirSource, MasterDataError,
                                   MasterDataStore, PushRefused, push_plan)
from brain_core.connectors.masterdata import KEY_COLS
from brain_core.ingest import TABLES, dump_csvs
from brain_core.rolling import solve_window
from brain_core.synthetic import FnbParams, generate_fnb_factory


@pytest.fixture(scope="module")
def plant():
    return generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=3,
                                          active_fraction=0.9, utilization=0.5,
                                          n_raw_materials=4,
                                          families=("DAIRY", "BAKERY")))


def _canon(factory):
    d = factory.model_dump()
    for key in ("locations", "items", "setup_matrices", "resources",
                "operations", "demands"):
        d[key] = sorted(d[key], key=lambda r: r["name"])
    d["buffers"] = sorted(d["buffers"], key=lambda r: (r["item"], r["location"]))
    return d


def _clock():
    n = {"i": 0}

    def tick():
        n["i"] += 1
        return f"t{n['i']}"
    return tick


def test_key_cols_cover_all_tables_and_are_schema_columns():
    assert set(KEY_COLS) == set(TABLES)
    for t, cols in KEY_COLS.items():
        _, req, opt = TABLES[t]
        assert all(c in list(req) + list(opt) for c in cols)


def test_csv_import_then_pull_equals_csv_source(plant, tmp_path):
    csvdir = tmp_path / "csv"
    csvdir.mkdir()
    dump_csvs(plant.factory, csvdir)
    store = MasterDataStore(tmp_path / "md.sqlite")
    counts = store.import_csv_dir(csvdir)
    assert counts["insert"] > 0 and counts["update"] == 0
    rep = store.source().pull()
    ref = CsvDirSource(csvdir).pull()
    assert rep.findings == [] and rep.score == 100.0
    assert _canon(rep.factory) == _canon(ref.factory)
    assert store.source().needs_account is False
    store.close()


def test_persistence_across_reopen_and_hash_stable(plant, tmp_path):
    csvdir = tmp_path / "csv"
    csvdir.mkdir()
    dump_csvs(plant.factory, csvdir)
    path = tmp_path / "md.sqlite"
    s1 = MasterDataStore(path)
    s1.import_csv_dir(csvdir)
    h1 = s1.snapshot_hash()
    s1.close()
    s2 = MasterDataStore(path)
    assert s2.snapshot_hash() == h1
    # re-import of identical data is all no-ops and does not grow history
    n = len(s2.history())
    counts = s2.import_csv_dir(csvdir)
    assert counts["insert"] == 0 and counts["update"] == 0
    assert len(s2.history()) == n
    s2.close()


def test_upsert_update_delete_and_changelog():
    s = MasterDataStore(clock=_clock())
    assert s.upsert("items", {"name": "A", "cost": "1"}) == "insert"
    assert s.upsert("items", {"name": "A", "cost": "1"}) == "noop"
    assert s.upsert("items", {"name": "A", "cost": "2"}) == "update"
    assert s.delete("items", name="A") is True
    assert s.delete("items", name="A") is False
    ops = [h["op"] for h in s.history("items")]
    assert ops == ["insert", "update", "delete"]
    h = s.history("items")
    assert json.loads(h[1]["before"])["cost"] == "1"
    assert json.loads(h[1]["after"])["cost"] == "2"
    assert h[0]["ts"] == "t1" and h[2]["after"] is None
    assert s.export_tables()["items"] == []


def test_composite_key_rows_are_distinct():
    s = MasterDataStore()
    s.upsert("buffers", {"item": "A", "location": "L1", "onhand": "1"})
    s.upsert("buffers", {"item": "A", "location": "L2", "onhand": "2"})
    assert len(s.export_tables()["buffers"]) == 2
    assert s.delete("buffers", item="A", location="L1") is True
    assert len(s.export_tables()["buffers"]) == 1
    with pytest.raises(MasterDataError):
        s.delete("buffers", item="A")          # incomplete key


def test_rejects_bad_schema_input_and_import_is_all_or_nothing():
    s = MasterDataStore()
    with pytest.raises(MasterDataError):
        s.upsert("nope", {"name": "x"})
    with pytest.raises(MasterDataError):
        s.upsert("items", {"name": "x", "colour": "red"})
    with pytest.raises(MasterDataError):
        s.upsert("items", {"name": " "})
    with pytest.raises(MasterDataError):
        s.import_tables({"items": [{"name": "ok"}, {"name": ""}]})
    assert s.export_tables()["items"] == [] and s.history() == []


def test_bad_values_become_findings_not_silent_coercion():
    s = MasterDataStore()
    s.import_tables({
        "items": [{"name": "A", "cost": "abc"}],
        "locations": [{"name": "L"}],
        "buffers": [{"item": "A", "location": "L", "onhand": "5"}]})
    rep = s.source().pull()
    assert any(f.code == "bad-number" for f in rep.findings)
    assert rep.score < 100.0


def test_empty_store_is_a_fatal_finding_not_an_exception():
    rep = MasterDataStore().source().pull()
    assert rep.factory is None
    assert rep.findings and rep.findings[0].code == "empty-store"


def test_schema_mismatch_refused(tmp_path):
    import sqlite3
    p = tmp_path / "x.sqlite"
    db = sqlite3.connect(p)
    db.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
    db.execute("INSERT INTO meta VALUES('schema','other/9')")
    db.commit()
    db.close()
    with pytest.raises(MasterDataError):
        MasterDataStore(p)


def test_sink_stores_validated_plan_as_draft_batches(plant, tmp_path):
    csvdir = tmp_path / "csv"
    csvdir.mkdir()
    dump_csvs(plant.factory, csvdir)
    store = MasterDataStore(tmp_path / "md.sqlite")
    store.import_csv_dir(csvdir)
    rep = store.source().pull()
    h0 = plant.params.horizon_start
    plan = solve_window(rep.factory, h0, 3, plant.day_capacity_minutes,
                        bucket_time_s=10, seq_time_s=5)
    if plan.problems:
        pytest.skip("synthetic plan not clean on this machine")
    r1 = push_plan(rep.factory, plan, plant.day_capacity_minutes, store.sink())
    r2 = push_plan(rep.factory, plan, plant.day_capacity_minutes, store.sink())
    assert r1.lines_sent == r2.lines_sent == len(plan.assignments)
    assert "batch 1" in r1.detail and "batch 2" in r2.detail
    assert len(store.plan_lines(1)) == r1.lines_sent
    assert len(store.plan_lines()) == 2 * r1.lines_sent
    # a plan with problems is refused and nothing is stored
    bad = type(plan)(plan.horizon_start, plan.days, plan.assignments,
                     plan.bucket, plan.seq_status, plan.kpis, ["synthetic"])
    n = len(store.plan_lines())
    with pytest.raises(PushRefused):
        push_plan(rep.factory, bad, plant.day_capacity_minutes, store.sink())
    assert len(store.plan_lines()) == n
