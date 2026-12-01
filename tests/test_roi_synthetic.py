from brain_core.roi import LABEL, compute_roi

GOOD = dict(changeover_hours_per_month=100, cost_per_line_hour=200, assumed_changeover_reduction_pct=10,
            late_orders_per_month=20, cost_per_late_order=500, assumed_late_reduction_pct=25,
            monthly_license_cost=1000, one_time_setup_cost=5000)


def test_arithmetic_and_label_on_every_output():
    r = compute_roi(GOOD)
    assert r["label"] == LABEL == "synthetic assumptions, not evidence"
    x = r["result"]
    assert x["assumed_monthly_changeover_saving"] == 2000.0
    assert x["assumed_monthly_late_order_saving"] == 2500.0
    assert x["assumed_monthly_net_of_license"] == 3500.0
    assert abs(x["assumed_payback_months"] - 5000 / 3500) < 1e-12
    assert "not a measurement" in r["disclaimer"]
    assert all(k.startswith("assumed_") or k == "payback_note" for k in x)


def test_no_defaults_no_figure_without_every_input():
    r = compute_roi({})
    assert r["ok"] is False and r["result"] is None and r["label"] == LABEL
    assert set(r["errors"]) >= {"cost_per_line_hour", "monthly_license_cost"}


def test_bad_inputs_rejected():
    for k, v in (("cost_per_line_hour", -1), ("assumed_late_reduction_pct", 101),
                 ("late_orders_per_month", float("nan")), ("monthly_license_cost", "5"),
                 ("one_time_setup_cost", True)):
        r = compute_roi({**GOOD, k: v})
        assert r["ok"] is False and k in r["errors"] and r["result"] is None
    assert "bogus" in compute_roi({**GOOD, "bogus": 1})["errors"]


def test_no_payback_when_net_not_positive():
    r = compute_roi({**GOOD, "monthly_license_cost": 99999})
    assert r["result"]["assumed_payback_months"] is None and "none" in r["result"]["payback_note"]
