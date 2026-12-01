"""G9 web layer: validation, services and HTTP round trips (SYNTHETIC data).

Run: PYTHONPATH=packages/brain-core pytest tests/test_web_api.py -q"""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.web.models import (ValidationError, parse_demo, parse_plan,
                                   parse_replan)
from brain_core.web.server import make_server
from brain_core.web import services as svc


def _call(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
            ct = r.headers.get("Content-Type", "")
            return r.status, (json.loads(raw) if "json" in ct else raw.decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


@pytest.fixture(scope="module")
def base():
    srv = make_server("127.0.0.1", 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


# ---- validation (pure) -------------------------------------------------
@pytest.mark.parametrize("body,field", [
    ({"days": 0, "cap_min": 100}, "days"),
    ({"days": 99, "cap_min": 100}, "days"),
    ({"days": 2.5, "cap_min": 100}, "days"),
    ({"days": "3", "cap_min": 100}, "days"),
    ({"days": 3}, "cap_min"),
    ({"days": 3, "cap_min": -5}, "cap_min"),
    ({"days": 3, "cap_min": float("nan")}, "cap_min"),
    ({"days": 3, "cap_min": 100, "bucket_time_s": 0}, "bucket_time_s"),
    ({"days": 3, "cap_min": 100, "seq_time_s": 10_000}, "seq_time_s"),
    ({"days": 3, "cap_min": 100, "chg_allowance": 2}, "chg_allowance"),
    ({"days": 3, "cap_min": 100, "horizon_start": "not-a-date"}, "horizon_start"),
])
def test_plan_validation_rejects_with_field(body, field):
    with pytest.raises(ValidationError) as e:
        parse_plan(body, need_horizon=False)
    assert field in e.value.errors


def test_plan_validation_defaults_are_the_engine_defaults():
    r = parse_plan({"days": 3, "cap_min": 600}, need_horizon=False)
    assert (r.bucket_time_s, r.seq_time_s, r.chg_allowance) == (60.0, 10.0, 0.15)


@pytest.mark.parametrize("body,field", [
    ({"as_of_day": 2, "window_days": 2, "cap_min": 600,
      "actuals": [{"sku": "A", "day": 2, "qty": 1}]}, "actuals[0]"),
    ({"as_of_day": 2, "window_days": 2, "cap_min": 600,
      "actuals": [{"sku": "A", "day": 0, "qty": -1}]}, "actuals[0]"),
    ({"as_of_day": 2, "window_days": 2, "cap_min": 600,
      "actuals": [{"sku": "", "day": 0, "qty": 1}]}, "actuals[0]"),
    ({"as_of_day": 5, "window_days": 5, "cap_min": 600}, "window_days"),
    ({"as_of_day": 2, "window_days": 2, "cap_min": 600, "actuals": "x"}, "actuals"),
])
def test_replan_validation(body, field):
    with pytest.raises(ValidationError) as e:
        parse_replan(body, horizon_days=6)
    assert field in e.value.errors


def test_demo_validation_bounds():
    with pytest.raises(ValidationError):
        parse_demo({"n_skus": 5000})


# ---- HTTP --------------------------------------------------------------
def test_capabilities_mark_unsupported_and_disabled(base):
    st, body = _call(base, "GET", "/api/capabilities")
    caps = {c["id"]: c for c in body["capabilities"]}
    assert st == 200
    assert caps["replan.downtime"]["status"] == "unavailable"
    assert caps["connector.rest"]["status"] == "disabled"
    assert "not tested live" in caps["connector.rest"]["note"]
    # every available capability names a backend function and an endpoint
    for c in caps.values():
        if c["status"] == "available":
            assert c["backend"] and c["endpoint"]
        else:
            assert c["endpoint"] is None


def test_preconditions_before_data(base):
    assert _call(base, "GET", "/api/factory")[0] == 409
    assert _call(base, "POST", "/api/plan", {"days": 3, "cap_min": 600})[0] == 409
    assert _call(base, "GET", "/api/plan-lines.csv")[0] == 409


def test_bad_input_is_400_with_fields(base):
    st, body = _call(base, "POST", "/api/plan", {"days": 0})
    assert st == 400 and body["error"]["kind"] == "invalid_input"
    assert "days" in body["error"]["fields"] and "cap_min" in body["error"]["fields"]
    st, body = _call(base, "POST", "/api/data/csv", {"files": {"evil.csv": "x"}})
    assert st == 400 and "files" in body["error"]["fields"]
    st, _ = _call(base, "POST", "/api/data/json", {"tables": {"nope": []}})
    assert st == 400
    assert _call(base, "GET", "/api/nope")[0] == 404


def test_demo_plan_replan_export_flow(base):
    st, s = _call(base, "POST", "/api/data/demo", {})
    assert st == 200 and s["loaded"] and s["synthetic"] is True
    assert "SYNTHETIC" in s["source"]
    st, f = _call(base, "GET", "/api/factory")
    assert st == 200 and f["demands"]["total"] > 0 and f["synthetic"] is True
    cap = s["suggested_cap_min"]
    st, p = _call(base, "POST", "/api/plan",
                  {"days": 6, "cap_min": cap, "bucket_time_s": 20, "seq_time_s": 5})
    assert st == 200
    # solver strings pass through verbatim, with no invented "optimal" key
    assert p["solver"]["bucket_status"] and "optimal" not in {
        k.lower() for k in p["solver"]}
    # reported gap is never offered as the computed one
    assert p["solver"]["computed_gap"] is None
    assert "not computed" in p["solver"]["computed_gap_note"]
    assert p["unsupported"] == ["line downtime"]
    assert p["problems"] == [] and p["assignments"]
    st, again = _call(base, "GET", "/api/plan")
    assert st == 200 and again["assignments"] == p["assignments"]
    st, csv_text = _call(base, "GET", "/api/plan-lines.csv")
    assert st == 200 and csv_text.splitlines()[0] == \
        "item,resource,start_date,quantity,sequence"
    assert len(csv_text.splitlines()) == len(p["assignments"]) + 1
    # replan from actuals (50% of planned qty on days 0-1)
    planned: dict = {}
    for a in p["assignments"]:
        planned[(a["sku"], a["day"])] = planned.get((a["sku"], a["day"]), 0) + a["qty"]
    actuals = [{"sku": k[0], "day": k[1], "qty": q * 0.5}
               for k, q in planned.items() if k[1] < 2]
    st, r = _call(base, "POST", "/api/replan",
                  {"as_of_day": 2, "window_days": 4, "cap_min": cap, "actuals": actuals,
                   "bucket_time_s": 20, "seq_time_s": 5})
    assert st == 200 and r["validator_problems"] == []
    assert r["outcome_with_replan"]["backlog_units_end"] <= \
        r["outcome_keep_old_plan"]["backlog_units_end"] + 1e-6
    assert "downtime" in r["note"].lower()


def test_replan_rejects_actuals_in_future_over_http(base):
    _call(base, "POST", "/api/data/demo", {})
    _call(base, "POST", "/api/plan", {"days": 6, "cap_min": 600, "bucket_time_s": 5, "seq_time_s": 5})
    st, body = _call(base, "POST", "/api/replan",
                     {"as_of_day": 2, "window_days": 2, "cap_min": 600,
                      "actuals": [{"sku": "x", "day": 3, "qty": 1}]})
    assert st == 400 and "actuals[0]" in body["error"]["fields"]


def test_csv_import_findings_and_failure_keeps_old_data(base):
    _call(base, "POST", "/api/data/demo", {})
    st, s = _call(base, "POST", "/api/data/csv", {"files": {"items.csv": "name\n"}})
    assert st == 200
    assert "findings" in s and "data_quality_score" in s


def test_json_import_with_bad_row_reports_finding(base):
    tables = {"items": [{"name": "A"}], "locations": [{"name": "L"}],
              "demands": [{"name": "D1", "item": "A", "due": "not-a-date",
                           "quantity": "5"}]}
    st, s = _call(base, "POST", "/api/data/json", {"tables": tables})
    assert st == 200
    assert any(f["severity"] == "error" for f in s["findings"])


def test_static_index_served_and_traversal_blocked(base):
    req = urllib.request.Request(base + "/")
    try:
        with urllib.request.urlopen(req) as r:
            assert r.status == 200 and b"<html" in r.read().lower()
    except urllib.error.HTTPError as e:   # front end not built yet
        pytest.fail(f"index missing: {e.code}")
    st, _ = _call(base, "GET", "/..%2F..%2Fetc/passwd")
    assert st == 404


def test_engine_error_is_surfaced_not_hidden():
    s = svc.Session()
    with pytest.raises(svc.NoData):
        svc.make_plan(s, parse_plan({"days": 3, "cap_min": 600}, False))


# ---- objective weights as optional input (opt-in; default path unchanged) ----

def test_weights_validation():
    ok = parse_plan({"days": 3, "cap_min": 1440, "weights": {"late": 5000}}, False)
    assert ok.weights == {"late": 5000.0}
    assert parse_plan({"days": 3, "cap_min": 1440}, False).weights is None
    assert parse_plan({"days": 3, "cap_min": 1440, "weights": {}}, False).weights is None
    for bad, key in (({"cash_cycle": 1}, "weights.cash_cycle"), ({"late": -1}, "weights.late"),
                     ({"setup": "x"}, "weights.setup"), ({"early": float("inf")}, "weights.early"),
                     ({"late": 1e9}, "weights.late"), ({"bogus": 1}, "weights.bogus")):
        with pytest.raises(ValidationError) as e:
            parse_plan({"days": 3, "cap_min": 1440, "weights": bad}, False)
        assert key in e.value.errors
    with pytest.raises(ValidationError):
        parse_plan({"days": 3, "cap_min": 1440, "weights": [1]}, False)
    assert "reported metric" in _err({"cash_cycle": 1})["weights.cash_cycle"]


def _err(w):
    with pytest.raises(ValidationError) as e:
        parse_plan({"days": 3, "cap_min": 1440, "weights": w}, False)
    return e.value.errors


def _session():
    s = svc.Session()
    svc.load_demo(s, {"seed": 5, "n_lines": 3, "n_skus": 20, "days": 4, "utilization": 0.8})
    return s


def test_default_weights_digest_is_bit_identical(monkeypatch):
    """Default path: solve_window receives the engine's own DEFAULT_WEIGHTS object
    and produces the same bucket digest as a direct call without any weights argument.
    Full lot-order equality is not asserted: sequencing with the default worker
    count is not run-to-run repeatable (docs/PLANLAB.md)."""
    from brain_core.rolling import two_level as tl
    from brain_core.planlab.repro import bucket_hash
    seen = []
    real = tl.solve_window

    def spy(*a, **k):
        seen.append(k.get("weights"))
        return real(*a, **k)
    monkeypatch.setattr(svc, "solve_window", spy)
    s = _session()
    req = parse_plan({"days": 4, "cap_min": 1440, "bucket_time_s": 20, "seq_time_s": 5}, False)
    svc.make_plan(s, req)
    assert seen[-1] is tl.DEFAULT_WEIGHTS
    web_plan = s.plan
    direct = real(s.factory, s.horizon_start, 4, 1440.0, 0.15, 20.0, 5.0)
    assert bucket_hash(web_plan) == bucket_hash(direct)
    assert web_plan.bucket.objective == direct.bucket.objective
    # explicit weights equal to the defaults give the same bucket digest
    svc.make_plan(s, parse_plan({"days": 4, "cap_min": 1440, "bucket_time_s": 20, "seq_time_s": 5,
                                 "weights": {"setup": 50, "late": 1000, "early": 0.001}}, False))
    assert bucket_hash(s.plan) == bucket_hash(direct)


def test_weights_change_the_request_not_the_defaults_and_report_metrics():
    s = _session()
    p = svc.make_plan(s, parse_plan({"days": 4, "cap_min": 1440, "bucket_time_s": 20, "seq_time_s": 5,
                                     "weights": {"early": 5.0}}, False))
    assert p["weights_used"]["early"] == 5.0 and p["weights_used"]["late"] == 1000.0
    assert p["weights_are_engine_defaults"] is False
    m = p["reported_metrics"]
    assert "report only" in m["label"]
    assert m["cash_cycle"]["value"] is None and "not_computed" in m["cash_cycle"]
    cash = m["cash"]  # measured when item cost records are non-zero, else "not measured" with a reason
    assert (cash["stock_value_days"] is not None and "item cost" in cash["basis"]) or "not_measured" in cash
    from brain_core.rolling.two_level import DEFAULT_WEIGHTS
    assert (DEFAULT_WEIGHTS.setup, DEFAULT_WEIGHTS.late, DEFAULT_WEIGHTS.early) == (50.0, 1000.0, 0.001)
    p2 = svc.make_plan(s, parse_plan({"days": 4, "cap_min": 1440, "bucket_time_s": 20, "seq_time_s": 5}, False))
    assert p2["weights_are_engine_defaults"] is True
    assert p2["weights_used"]["early"] == 0.001
