"""gap_decomp refuses (before any solve of the MIP) when the weights or the
pools differ from the CMP row it is compared with."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(tmp_path, cmp_row):
    c = tmp_path / "cmp.json"
    c.write_text(json.dumps(cmp_row))
    out = tmp_path / "o.json"
    env = {**os.environ, "PYTHONPATH": os.path.join(
        ROOT, "packages", "brain-core"), "BRAIN_LINKING_M": "v2",
        "CMP_SUPPLIER_FACTOR": "0.9", "CMP_LABOR_FACTOR": "0.9"}
    p = subprocess.run([sys.executable, os.path.join(
        ROOT, "benchmarks", "gap_decomp.py"), "100003", "5", str(out),
        str(c)], env=env, capture_output=True, text=True, timeout=300)
    return p.returncode, json.loads(out.read_text())


def test_different_weights_are_refused(tmp_path):
    rc, o = _run(tmp_path, {"weights": {"setup": 2.3, "late": 1000,
                                        "early": 0.001, "energy": 0},
                            "pools_hash": "x", "cg": {"lower_bound": 1.0}})
    assert rc == 2 and "refused" in o


def test_different_pools_are_refused(tmp_path):
    rc, o = _run(tmp_path, {"weights": {"setup": 50, "late": 1000,
                                        "early": 0.001, "energy": 0},
                            "pools_hash": "deadbeef",
                            "cg": {"lower_bound": 1.0}})
    assert rc == 3 and o["refused"] == "pools_hash differs"
