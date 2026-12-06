"""G9 piece 1d: frePPLe CSV-folder importer (docs/G9-OPEN-BASE-EVALUATION.md).
Hand-written files in the frePPLe layout (synthetic, layout tests only; no
frePPLe was run, no real plant data)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.connectors import (FrepplePlanCsvSource, MasterDataStore,
                                   duration_seconds)

FILES = {
    "location.csv": "name,description\nPLANT,Main plant\n",
    "item.csv": "name,description,cost,uom\nRAW,raw,2.5,kg\nFG,finished,10,kg\n",
    "resource.csv": "name,location,maximum,efficiency\nLINE1,PLANT,1,80\n",
    "operation.csv": ("name,item,location,duration,duration_per,sizeminimum,type\n"
                      "MAKE-FG,FG,PLANT,01:30:00,0:00:30,10,time_per\n"),
    "operationresource.csv": "operation,resource,quantity\nMAKE-FG,LINE1,1\n",
    "operationmaterial.csv": "operation,item,quantity\nMAKE-FG,RAW,-1.05\nMAKE-FG,FG,1\n",
    "buffer.csv": "item,location,onhand\nRAW,PLANT,100\n",
    "demand.csv": "name,item,location,due,quantity,priority\nO1,FG,PLANT,2026-03-02,40,1\n",
}


def _write(d, files=FILES):
    for n, t in files.items():
        (d / n).write_text(t)


@pytest.mark.parametrize("text,secs", [
    ("90", 90), ("1:30", 90), ("01:30:00", 5400), ("1 02:00:00", 93600),
    ("PT90M", 5400), ("P1DT2H", 93600), ("PT0.5S", 0.5), ("00:00:30.5", 30.5),
    ("-0:00:10", -10)])
def test_duration_forms(text, secs):
    assert duration_seconds(text) == pytest.approx(secs)


@pytest.mark.parametrize("bad", ["", "abc", "P", "PT", "1:2:3:4", "1h"])
def test_duration_rejects(bad):
    with pytest.raises(ValueError):
        duration_seconds(bad)


def test_pull_maps_units_and_signs(tmp_path):
    _write(tmp_path)
    rep = FrepplePlanCsvSource(tmp_path).pull()
    assert rep.factory is not None
    # unmapped column "type" is disclosed, nothing else is wrong
    assert [f.code for f in rep.findings] == ["unmapped-columns"]
    fac = rep.factory
    op = fac.operations[0]
    assert op.duration.total_seconds() == 5400            # 01:30:00
    assert op.size_minimum == 10
    assert fac.resources[0].efficiency == pytest.approx(0.8)   # 80 % -> 0.8
    qty = {m.item: m.quantity for m in op.materials}
    assert qty == {"RAW": -1.05, "FG": 1.0}                # sign kept
    assert fac.demands[0].quantity == 40
    assert FrepplePlanCsvSource.needs_account is False


def test_semicolon_delimiter_and_part_files(tmp_path):
    files = dict(FILES)
    files["item.csv"] = "name;description;cost;uom\nRAW;raw;2.5;kg\nFG;fin;10;kg\n"
    del files["demand.csv"]
    files["demand.part1.csv"] = FILES["demand.csv"]
    _write(tmp_path, files)
    rep = FrepplePlanCsvSource(tmp_path).pull()
    assert len(rep.factory.items) == 2 and len(rep.factory.demands) == 1


def test_bad_rows_are_findings_not_coercion(tmp_path):
    files = dict(FILES)
    files["operation.csv"] = ("name,item,location,duration\n"
                              "MAKE-FG,FG,PLANT,soon\n")
    files["demand.csv"] = ("name,item,location,due,quantity\n"
                           "O1,FG,PLANT,2026-03-02,many\n"
                           ",FG,PLANT,2026-03-02,5\n")
    _write(tmp_path, files)
    rep = FrepplePlanCsvSource(tmp_path).pull()
    codes = {f.code for f in rep.findings}
    assert {"bad-duration", "bad-number", "missing-field"} <= codes
    assert rep.score < 100.0


def test_empty_folder_is_fatal_finding(tmp_path):
    rep = FrepplePlanCsvSource(tmp_path).pull()
    assert rep.factory is None and rep.findings[0].code == "no-frepple-files"


def test_frepple_to_masterdata_store_roundtrip(tmp_path):
    """Own layer on top: frePPLe files -> report -> same tables in the store."""
    _write(tmp_path)
    direct = FrepplePlanCsvSource(tmp_path).pull()
    from brain_core.connectors.frepple_csv import (FILES as OBJS, _find,
                                                   _read,
                                                   frepple_rows_to_tables)
    files = {o: _read(_find(tmp_path, o), [], o) for o in OBJS
             if _find(tmp_path, o)}
    tables, _ = frepple_rows_to_tables(files)
    store = MasterDataStore()
    store.import_tables(tables)
    via = store.source().pull()
    assert via.factory.model_dump() == direct.factory.model_dump()
