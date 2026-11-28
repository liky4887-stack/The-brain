"""mono_only rows carry weights, pools_hash and the flat fields the guarded
comparison reads. Fail-before: no weights, no pools_hash, no objective key,
so compare_cg_monolith.py refused every mono_only row (weights_not_recorded)."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
from brain_core.guards.weights_guard import row_weights  # noqa: E402


def test_row_has_weights_pools_hash_and_flat_fields(tmp_path):
    out = tmp_path / "m.json"
    env = {**os.environ, "CMP_SIZE": "2", "CMP_SUPPLIER_FACTOR": "0.9",
           "CMP_LABOR_FACTOR": "0.9", "BRAIN_LINKING_M": "v2",
           "PYTHONPATH": str(ROOT / "packages" / "brain-core")}
    r = subprocess.run([sys.executable, str(ROOT / "benchmarks"
                                            / "mono_only.py"), "100003",
                        "30", str(out)], env=env, capture_output=True,
                       text=True, timeout=100)
    assert r.returncode == 0, r.stderr[-400:]
    d = json.loads(out.read_text())
    assert row_weights(d) == {"setup": 50.0, "late": 1000.0, "early": 0.001}
    assert d["pools_hash"] and d["objective"] is not None
    assert d["limit_s"] == 30 and "gap" in d
