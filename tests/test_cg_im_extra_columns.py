"""cg_im_extra_columns refuses (guard before any CG) on different weights or
pools, like cg_integer_master."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(tmp_path, ref):
    d = tmp_path / "codespace-results" / "monolong"
    d.mkdir(parents=True)
    (d / "mono-100003.json").write_text(json.dumps(ref))
    env = {**os.environ, "PYTHONPATH": str(ROOT / "packages" / "brain-core"),
           "BRAIN_LINKING_M": "v2", "CMP_SUPPLIER_FACTOR": "0.9",
           "CMP_LABOR_FACTOR": "0.9"}
    out = tmp_path / "o.json"
    p = subprocess.run([sys.executable, str(ROOT / "benchmarks" /
                                            "cg_im_extra_columns.py"),
                        "100003", str(out), str(tmp_path)], env=env,
                       capture_output=True, text=True, timeout=300)
    return p.returncode, json.loads(out.read_text())


def test_refuses_different_weights(tmp_path):
    rc, o = _run(tmp_path, {"weights": {"setup": 2.3, "late": 1000,
                                        "early": 0.001, "energy": 0},
                            "pools_hash": "x"})
    assert rc == 2 and "refused" in o


def test_refuses_pools_mismatch(tmp_path):
    rc, o = _run(tmp_path / "b", {"weights": {"setup": 50, "late": 1000,
                                              "early": 0.001, "energy": 0},
                                  "pools_hash": "deadbeef"})
    assert rc == 3 and o["refused"] == "pools_hash differs"
