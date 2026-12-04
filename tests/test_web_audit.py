"""Audit trail and decision recording of the local web tool (SYNTHETIC data).

Run: PYTHONPATH=packages/brain-core pytest tests/test_web_audit.py -q"""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.web.audit import GENESIS, AuditLog
from brain_core.web.server import make_server


def test_chain_links_and_verifies():
    log = AuditLog()
    a = log.record("plan_made", detail="3 days")
    b = log.record("decision", finding="x", decision="approve", actor="a")
    assert a["prev"] == GENESIS and b["prev"] == a["hash"] and (a["seq"], b["seq"]) == (1, 2)
    assert log.verify() == {"ok": True, "count": 2, "first_bad_seq": None}


def test_editing_or_deleting_a_middle_entry_is_detected():
    log = AuditLog()
    for i in range(4):
        log.record("plan_made", detail=f"run {i}")
    log._entries[1]["detail"] = "rewritten"
    assert log.verify()["first_bad_seq"] == 2
    log2 = AuditLog()
    for i in range(4):
        log2.record("plan_made", detail=f"run {i}")
    del log2._entries[1]
    assert log2.verify()["ok"] is False


def test_truncating_the_newest_entries_is_NOT_detected():
    """Known limit, stated in the UI text: a chain cannot show removal of its tail."""
    log = AuditLog()
    for i in range(3):
        log.record("plan_made", detail=str(i))
    del log._entries[-1]
    assert log.verify()["ok"] is True


def test_file_persistence_roundtrip_and_tamper(tmp_path):
    p = tmp_path / "audit.jsonl"
    log = AuditLog(p)
    log.record("data_loaded", detail="demo")
    log.record("decision", finding="f", decision="reject", note="n", actor="me")
    again = AuditLog(p)
    assert again.verify()["ok"] and [e["seq"] for e in again.entries()] == [1, 2]
    lines = p.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[0])
    rec["detail"] = "other"
    p.write_text(json.dumps(rec) + "\n" + lines[1] + "\n", encoding="utf-8")
    assert AuditLog(p).verify() == {"ok": False, "count": 0, "first_bad_seq": 1}


def test_rejects_unknown_kind_and_long_or_non_text_fields():
    log = AuditLog()
    with pytest.raises(ValueError):
        log.record("something_else")
    with pytest.raises(ValueError):
        log.record("decision", note="x" * 1001)
    with pytest.raises(ValueError):
        log.record("decision", note=5)  # type: ignore[arg-type]  # reason: deliberately wrong type under test
    assert log.entries() == []


def _call(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


@pytest.fixture()
def base():
    srv = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_decision_needs_a_plan_then_validates_then_records(base):
    st, body = _call(base, "POST", "/api/decisions", {"finding": "f", "decision": "approve"})
    assert st == 409 and body["error"]["kind"] == "precondition"
    st, _ = _call(base, "POST", "/api/data/demo", {"seed": 7, "n_lines": 2, "n_skus": 4, "days": 3})
    assert st == 200
    st, _ = _call(base, "POST", "/api/plan", {"days": 2, "cap_min": 600, "bucket_time_s": 5, "seq_time_s": 5})
    assert st == 200
    for bad, field in (({"decision": "approve"}, "finding"), ({"finding": "f"}, "decision"),
                       ({"finding": "f", "decision": "maybe"}, "decision"),
                       ({"finding": "f", "decision": "approve", "note": "x" * 1001}, "note"),
                       ({"finding": "f", "decision": "approve", "actor": 3}, "actor")):
        st, body = _call(base, "POST", "/api/decisions", bad)
        assert st == 400 and field in body["error"]["fields"], (bad, body)
    st, e = _call(base, "POST", "/api/decisions", {"finding": " Late SKU 3 ", "decision": "defer", "note": "wait for supplier"})
    assert st == 200 and e["decision"] == "defer" and e["finding"] == "Late SKU 3" and e["actor"].startswith("unnamed")
    st, a = _call(base, "GET", "/api/audit")
    kinds = [x["kind"] for x in a["entries"]]
    assert kinds == ["data_loaded", "plan_made", "decision"] and a["chain"]["ok"] and a["persisted"] is False
    assert "typed label" in a["note"]


def test_a_decision_does_not_change_the_plan(base):
    _call(base, "POST", "/api/data/demo", {"seed": 7, "n_lines": 2, "n_skus": 4, "days": 3})
    _call(base, "POST", "/api/plan", {"days": 2, "cap_min": 600, "bucket_time_s": 5, "seq_time_s": 5})
    before = _call(base, "GET", "/api/plan")[1]
    _call(base, "POST", "/api/decisions", {"finding": "f", "decision": "approve"})
    assert _call(base, "GET", "/api/plan")[1] == before


def test_failed_csv_import_is_not_logged_as_data_loaded(base):
    st, out = _call(base, "POST", "/api/data/csv", {"files": {"lines.csv": ""}})
    a = _call(base, "GET", "/api/audit")[1]
    assert not any(e["kind"] == "data_loaded" for e in a["entries"]) or not out.get("import_failed")


def test_capability_is_declared_with_backend_and_endpoint(base):
    st, d = _call(base, "GET", "/api/capabilities")
    c = {x["id"]: x for x in d["capabilities"]}["decision.audit"]
    assert c["status"] == "available" and c["backend"] and "/api/decisions" in c["endpoint"]


def test_explain_late_endpoint_needs_a_plan_and_is_read_only(base):
    st, body = _call(base, "GET", "/api/explain/late")
    assert st in (409, 400) and body["error"]["kind"] in ("precondition", "no_data")
    _call(base, "POST", "/api/data/demo", {"seed": 7, "n_lines": 2, "n_skus": 4, "days": 3})
    _call(base, "POST", "/api/plan", {"days": 2, "cap_min": 200, "bucket_time_s": 5, "seq_time_s": 5})
    before = _call(base, "GET", "/api/plan")[1]
    st, d = _call(base, "GET", "/api/explain/late")
    assert st == 200 and isinstance(d["orders"], list) and "first-due-first" in d["note"]
    assert _call(base, "GET", "/api/plan")[1] == before
    cap = {x["id"]: x for x in _call(base, "GET", "/api/capabilities")[1]["capabilities"]}["plan.late.why"]
    assert cap["status"] == "available" and cap["endpoint"] == "GET /api/explain/late"


def test_explain_late_orders_cover_exactly_the_late_skus_of_the_plan(base):
    _call(base, "POST", "/api/data/demo", {"seed": 7, "n_lines": 2, "n_skus": 12, "days": 6})
    _call(base, "POST", "/api/plan", {"days": 6, "cap_min": 150, "bucket_time_s": 5, "seq_time_s": 5})
    plan = _call(base, "GET", "/api/plan")[1]
    got = {o["item"] for o in _call(base, "GET", "/api/explain/late")[1]["orders"]}
    assert got == {x["sku"] for x in plan["late"]["late_skus"]} and got
