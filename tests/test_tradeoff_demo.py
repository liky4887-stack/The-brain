"""Cross-department trade-off demo (SYNTHETIC): metrics are report only."""
from brain_core.planlab.tradeoff import DEPARTMENT_SCENARIOS, department_views


def test_department_views_report_only_and_labelled():
    v = department_views(bucket_time_s=10.0, seq_time_s=3.0)
    assert set(v) == {s.name for s in DEPARTMENT_SCENARIOS}
    for name, d in v.items():
        assert "SYNTHETIC" in d["label"] and "not constraints" in d["label"]
        assert d["plan"]["validator_problems"] == 0
        assert d["cash_cycle"]["value"] is None
        assert d["warehouse"]["peak_stock_units"] > 0
        assert d["purchasing"]["total_units"] > 0
    # the departments do pull in different directions on this plant (measured)
    wh = v["Warehouse first (low stock)"]["warehouse"]["stock_unit_days"]
    base = v["base (default weights)"]["warehouse"]["stock_unit_days"]
    assert wh < base


def test_metrics_module_adds_no_constraint():
    import inspect
    from brain_core.planlab import metrics
    src = inspect.getsource(metrics)
    assert "solve_window" not in src and "milp" not in src
