"""Messy SYNTHETIC CSV through the real import path. Records what the importer
actually says (codes and wording), including gaps. No solver is run."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.web import services as svc
from brain_core.web.models import ValidationError

GOOD = {"items.csv": "name,cost,unit\nA,1,kg\nB,2,kg\n",
        "resources.csv": "name,maximum\nL1,1\n",
        "demands.csv": "name,item,due,quantity\nD1,A,2026-12-05,100\nD2,B,2026-12-06,50\n"}


def _load(files):
    s = svc.Session()
    svc.load_csv_files(s, files)
    return s


def _codes(s):
    return [(f.code, f.table, f.row) for f in s.findings]


def test_clean_files_have_no_findings():
    s = _load(GOOD)
    assert s.findings == [] and s.score == 100.0 and s.rows_kept == s.rows_read == 5


def test_missing_required_column_is_named():
    s = _load({**GOOD, "demands.csv": "name,item,due\nD1,A,2026-12-05\n"})
    f = s.findings[0]
    assert (f.code, f.severity) == ("missing-column", "error")
    assert "lacks required column(s): quantity" in f.detail


def test_bad_dates_name_row_and_value_and_good_rows_survive():
    s = _load({**GOOD, "demands.csv": "name,item,due,quantity\nD1,A,not-a-date,100\nD2,B,31/12/2026,50\nD3,B,2026-12-06,50\n"})
    assert _codes(s) == [("bad-date", "demands", 1), ("bad-date", "demands", 2)]
    assert "'31/12/2026' is not an ISO date" in s.findings[1].detail
    assert s.rows_kept == s.rows_read - 2


def test_duplicate_key_is_reported_later_row_skipped():
    s = _load({**GOOD, "items.csv": "name,cost,unit\nA,1,kg\nA,2,kg\nB,2,kg\n"})
    f = s.findings[0]
    assert f.code == "duplicate-key" and "later rows skipped" in f.detail
    # fixed: the kept counter drops for the skipped duplicate (6 read, 5 kept)
    assert (s.rows_read, s.rows_kept) == (6, 5)


def test_bad_and_negative_numbers():
    s = _load({**GOOD, "demands.csv": "name,item,due,quantity\nD1,A,2026-12-05,abc\nD2,B,2026-12-06,-5\n"})
    assert [c[0] for c in _codes(s)] == ["bad-number", "invalid-row"]
    assert "'abc' is not a number" in s.findings[0].detail


def test_unknown_item_reference():
    s = _load({**GOOD, "demands.csv": "name,item,due,quantity\nD1,ZZZ,2026-12-05,10\n"})
    assert s.findings[0].code == "unknown-item" and "'ZZZ' not in items.csv" in s.findings[0].detail


def test_empty_file_and_header_only_file():
    s = _load({**GOOD, "items.csv": ""})
    assert s.findings[0].code == "empty-file" and "no header row" in s.findings[0].detail
    assert any(f.code == "unknown-item" for f in s.findings)
    s = _load({**GOOD, "demands.csv": "name,item,due,quantity\n"})
    # fixed: header-only is reported (info, not scored); the score stays 100
    assert [(f.code, f.severity, f.table) for f in s.findings] == [("header-only", "info", "demands")]
    assert s.score == 100.0


def test_unknown_file_name_is_rejected_with_the_allowed_list():
    with pytest.raises(ValidationError) as e:
        _load({**GOOD, "notes.csv": "x\n1"})
    assert "unknown file 'notes.csv'" in e.value.errors["files"] and "items.csv" in e.value.errors["files"]


def test_wrong_delimiter_looks_like_missing_columns():
    s = _load({**GOOD, "demands.csv": "name;item;due;quantity\nD1;A;2026-12-05;100\n"})
    f = s.findings[0]
    assert (f.code, f.severity) == ("wrong-delimiter", "error") and "semicolon-separated" in f.detail
    assert s.factory is not None or s.rows_kept == 0   # not parsed: no silent decimal-comma risk
    s = _load({**GOOD, "demands.csv": "name\titem\tdue\tquantity\nD1\tA\t2026-12-05\t100\n"})
    assert s.findings[0].code == "wrong-delimiter" and "tab-separated" in s.findings[0].detail


def test_genuinely_missing_column_in_a_semicolon_file_stays_missing_column():
    s = _load({**GOOD, "demands.csv": "name;item;due\nD1;A;2026-12-05\n"})
    assert s.findings[0].code == "missing-column"


def test_wrong_encoding_replacement_chars_are_reported():
    # fixed: U+FFFD (what the browser gives for non-UTF-8 bytes) is a warning that names the row.
    s = _load({**GOOD, "items.csv": "name,cost,unit\nCaf\ufffd,1,kg\nA,1,kg\nB,2,kg\n"})
    f = [f for f in s.findings if f.code == "invalid-encoding"]
    assert len(f) == 1 and f[0].severity == "warning" and f[0].row == 1 and "U+FFFD" in f[0].detail
    assert s.score == 99.0   # one warning, WARN_W = 1


def test_invalid_utf8_bytes_on_disk_are_reported_not_crashed(tmp_path):
    from brain_core.ingest import load_csvs
    for n, t in GOOD.items():
        (tmp_path / n).write_text(t, encoding="utf-8")
    (tmp_path / "items.csv").write_bytes(b"name,cost,unit\nCaf\xe9,1,kg\nA,1,kg\nB,2,kg\n")
    rep = load_csvs(tmp_path)
    assert any(f.code == "invalid-encoding" for f in rep.findings)


def test_utf8_bom_is_tolerated():
    # fixed: a leading BOM no longer hides the first header
    s = _load({**GOOD, "items.csv": "\ufeffname,cost,unit\nA,1,kg\nB,2,kg\n"})
    assert s.findings == [] and s.score == 100.0


def test_oversized_upload_is_rejected():
    big = "name,cost,unit\n" + "A,1,kg\n" * 900_000
    with pytest.raises(ValidationError) as e:
        _load({**GOOD, "items.csv": big})
    assert "upload over" in e.value.errors["files"]
