"""Backend pieces behind the UI structure items (SYNTHETIC data, additive)."""
import io
import json
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.web.server import make_server


def _get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=120) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read(), ""


def _post(base, path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.status, json.loads(r.read())


@pytest.fixture(scope="module")
def base():
    srv = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_csv_schema_lists_every_file_with_columns(base):
    st, raw, _ = _get(base, "/api/csv-schema")
    d = json.loads(raw)
    names = {f["file"] for f in d["files"]}
    assert st == 200 and {"items.csv", "demands.csv", "resources.csv"} <= names
    dem = next(f for f in d["files"] if f["file"] == "demands.csv")
    assert dem["required"] == ["name", "item", "due", "quantity"]


def test_timeline_and_xlsx_need_a_plan_first(base):
    assert _get(base, "/api/plan-timeline")[0] == 409
    assert _get(base, "/api/plan.xlsx")[0] == 409


def test_timeline_blocks_and_xlsx_after_a_plan(base):
    _post(base, "/api/data/demo", {"seed": 3, "n_lines": 2, "n_skus": 12, "days": 4})
    _, plan = _post(base, "/api/plan", {"days": 4, "cap_min": 1440,
                                        "bucket_time_s": 10, "seq_time_s": 3})
    st, raw, _ = _get(base, "/api/plan-timeline")
    tl = json.loads(raw)
    assert st == 200 and tl["blocks"] and tl["not_replayed"]
    assert tl["replay_findings"] == []
    for b in tl["blocks"]:
        assert b["end_min"] >= b["start_min"] >= 0
    # blocks match the plan's lots one to one
    assert len(tl["blocks"]) == len(plan["assignments"])
    st, raw, ct = _get(base, "/api/plan.xlsx")
    assert st == 200 and "spreadsheetml" in ct
    z = zipfile.ZipFile(io.BytesIO(raw))
    assert "xl/worksheets/sheet1.xml" in z.namelist() and "xl/worksheets/sheet2.xml" in z.namelist()
    assert b"Timeline" in z.read("xl/workbook.xml")
    assert z.read("xl/worksheets/sheet2.xml").count(b"<row") == len(tl["blocks"]) + 1


def test_new_capabilities_are_declared_with_backend_and_endpoint(base):
    d = json.loads(_get(base, "/api/capabilities")[1])
    caps = {c["id"]: c for c in d["capabilities"]}
    for k in ("data.csv-schema", "plan.timeline", "export.xlsx"):
        assert caps[k]["status"] == "available" and caps[k]["backend"] and caps[k]["endpoint"]
