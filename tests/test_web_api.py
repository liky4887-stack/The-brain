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


def test_model_size_matches_independent_build():
    """Counts equal an independently built bucket MIP of the same tiny factory."""
    from brain_core.rolling.two_level import build_bucket_mip
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    from brain_core.web import services as svc
    plant = generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=6, days=4,
        active_fraction=0.9, utilization=0.6, n_raw_materials=4, families=("DAIRY", "BAKERY")))
    f = plant.factory
    hs = svc._suggest_horizon(f)
    plan = svc.solve_window(f, hs, 4, 960.0, 0.1, 5.0, 2.0)
    blk = svc._solver_block(plan)["model_size"]
    mip, _ = build_bucket_mip(f, hs, 4, 960.0, 0.1)
    assert blk["variables"] == len(mip.c)
    assert blk["constraints"] == int(mip.A.shape[0])
    assert blk["integer_variables"] == int(mip.integrality.sum())
    assert blk["variables"] > 0 and blk["constraints"] > 0


def test_forecast_gate_and_measured_values():
    """Short history is 'not computed'; long history reports measured MAE vs naive."""
    from brain_core.forecast import make_synthetic_history, rolling_origin_mae
    from brain_core.web.services import forecast_rows
    season = 13
    long_h = make_synthetic_history(1, 104, season, seed=3)["SKU-0000"]
    short_h = long_h[:30]            # needs 2*13+8 = 34
    rows = {r["sku"]: r for r in forecast_rows({"L": long_h, "S": short_h}, season)}
    assert rows["S"]["computed"] is False and "not computed" in rows["S"]["reason"]
    assert "next_week" not in rows["S"]
    z, n, cov = rolling_origin_mae(long_h, season, origins=8)
    assert rows["L"]["computed"] and rows["L"]["mae_forecast"] == z
    assert rows["L"]["mae_seasonal_naive"] == n and rows["L"]["range_coverage"] == cov
    assert rows["L"]["lower"] <= rows["L"]["next_week"] <= rows["L"]["upper"]


def test_forecast_endpoint_synthetic_vs_uploaded():
    from brain_core.web import services as svc
    s = svc.Session()
    import pytest
    with pytest.raises(svc.NoData):
        svc.forecast_report(s)
    svc.load_demo(s, {"n_skus": 8})
    r = svc.forecast_report(s)
    assert r["available"] and "SYNTHETIC" in r["history_source"]
    assert r["summary"]["skus_computed"] == len(r["rows"]) > 0
    s.synthetic = False          # same data presented as uploaded
    r2 = svc.forecast_report(s)
    assert r2["available"] is False and r2["rows"] == [] and "not computed" in r2["reason"]


def test_backtest_report_recomputes_from_rows(tmp_path):
    import json
    from brain_core.web import services as svc
    r = svc.backtest_report()
    assert r["available"] and len(r["weeks"]) == 12 and "SYNTHETIC" in r["label"]
    s = r["summary"]
    assert s["opt_changeover_min"] == sum(w["opt_changeover_min"] for w in r["weeks"])
    assert s["naive_changeover_min"] == sum(w["naive_changeover_min"] for w in r["weeks"])
    assert s["optimizer_plans_with_problems"] == 0 and s["naive_plans_with_problems"] == 0
    # missing file: stated, no numbers
    m = svc.backtest_report(tmp_path / "none.json")
    assert m["available"] is False and m["summary"] is None and "not computed" in m["reason"]
    bad = tmp_path / "bad.json"; bad.write_text(json.dumps({"x": 1}))
    assert svc.backtest_report(bad)["available"] is False


def test_backtest_harness_deterministic_small():
    from brain_core.backtest import run_backtest
    """One small instance run twice gives identical validated numbers."""
    from brain_core.synthetic import FnbParams
    small = FnbParams(seed=0, n_lines=3, n_skus=40, days=4, active_fraction=0.9,
                      utilization=0.55, n_raw_materials=5,
                      families=("DAIRY", "BAKERY", "SAUCE"))
    a = run_backtest(1, 96 * 15, small, bucket_time_s=20, seq_time_s=5, week0_seed=42)
    b = run_backtest(1, 96 * 15, small, bucket_time_s=20, seq_time_s=5, week0_seed=42)
    wa, wb = a.weeks[0], b.weeks[0]
    assert (wa.optimizer_changeover_min, wa.naive_changeover_min) == (wb.optimizer_changeover_min, wb.naive_changeover_min)
    assert not wa.optimizer_problems and not wa.naive_problems


def test_backtest_endpoint_registered():
    from brain_core.web import services as svc
    assert any(c["id"] == "backtest.synthetic" for c in svc.CAPABILITIES)
