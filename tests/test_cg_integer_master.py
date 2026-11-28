"""cg_integer_master: verdict logic and refusals (guard before any CG)."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
sys.path.insert(0, str(ROOT / "benchmarks"))

import cg_integer_master as m  # noqa: E402


def test_no_ordering_claim_when_not_converged():
    v = m.verdict(1.0e8, 2436.6, True, 1.0e9, converged=False)
    assert v == ["cg_not_converged_or_artificial_used_no_ordering_claim"]
    assert m.verdict(1.0, 2.0, True, 2.0, converged=True, artificial=5.0) == v


def test_cg_above_reference_is_an_error_and_equal_is_named():
    assert "cg_lp_above_reference_ERROR" in m.verdict(3000.0, 2436.6, True,
                                                      2436.6)
    v = m.verdict(1980.0, 2436.6, True, 2436.6)
    assert "cg_lp_not_above_reference" in v
    assert "im_equals_reference_optimum" in v
    assert "im_equals_reference_incumbent" in m.verdict(1980.0, 2436.6, False,
                                                        2436.6)
    assert "im_below_PROVEN_optimum_ERROR" in m.verdict(1980.0, 2436.6, True,
                                                        2400.0)
    assert "im_no_valid_upper_bound" in m.verdict(1980.0, 2436.6, True, None)


def _run(tmp_path, ref):
    d = tmp_path / "codespace-results" / "monolong"
    d.mkdir(parents=True)
    (d / "mono-100003.json").write_text(json.dumps(ref))
    env = {**os.environ, "PYTHONPATH": str(ROOT / "packages" / "brain-core"),
           "BRAIN_LINKING_M": "v2", "CMP_SUPPLIER_FACTOR": "0.9",
           "CMP_LABOR_FACTOR": "0.9"}
    out = tmp_path / "o.json"
    p = subprocess.run([sys.executable, str(ROOT / "benchmarks" /
                                            "cg_integer_master.py"),
                        "100003", str(out), str(tmp_path)], env=env,
                       capture_output=True, text=True, timeout=300)
    return p.returncode, json.loads(out.read_text())


def test_refuses_different_weights_and_pools(tmp_path):
    rc, o = _run(tmp_path, {"weights": {"setup": 2.3, "late": 1000,
                                        "early": 0.001, "energy": 0},
                            "pools_hash": "x"})
    assert rc == 2 and "refused" in o


def test_refuses_pools_hash_mismatch(tmp_path):
    rc, o = _run(tmp_path / "b", {"weights": {"setup": 50, "late": 1000,
                                              "early": 0.001, "energy": 0},
                                  "pools_hash": "deadbeef"})
    assert rc == 3 and o["refused"] == "pools_hash differs"
