"""G9 piece 3: cockpit page (docs/G9-COCKPIT.md). SYNTHETIC data only."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.cockpit.page import render_cockpit_html
from brain_core.rolling import solve_window
from brain_core.synthetic import FnbParams, generate_fnb_factory


def _plant():
    p = generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=6,
                                       active_fraction=0.9, utilization=0.5,
                                       n_raw_materials=4,
                                       families=("DAIRY", "BAKERY")))
    pl = solve_window(p.factory, p.params.horizon_start, 6,
                      p.day_capacity_minutes, bucket_time_s=20, seq_time_s=5)
    return p, pl


def test_page_sections_label_and_no_scripts():
    p, pl = _plant()
    h = render_cockpit_html(p.factory, pl, p.day_capacity_minutes, None,
                            "SYNTHETIC demo <b>x</b>")
    for part in ("Planner cockpit", "<svg", "Late orders",
                 "Validator findings", "not reported"):
        assert part in h
    assert "<script" not in h and "http://" not in h.replace(
        "http://www.w3.org/2000/svg", "")
    assert "&lt;b&gt;x&lt;/b&gt;" in h          # labels are escaped


def test_badge_never_defaults_to_ok_and_flags_inconsistent():
    p, pl = _plant()
    assert "consistent</span>" not in render_cockpit_html(
        p.factory, pl, p.day_capacity_minutes, None)
    bad = render_cockpit_html(p.factory, pl, p.day_capacity_minutes,
                              "optimal-inconsistent")
    assert "red" in bad and "not proven optimal" in bad


def test_cli_writes_labelled_synthetic_page(tmp_path):
    from brain_core.cockpit.__main__ import main
    out = tmp_path / "c.html"
    assert main(["--out", str(out)]) == 0
    h = out.read_text(encoding="utf-8")
    assert "SYNTHETIC demo data" in h and "<svg" in h
