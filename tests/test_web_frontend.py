"""G9 web front end: runs the dependency-free JS unit tests (Node) and checks
that every UI control is bound to a capability the server really reports."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))

from brain_core.web.services import capabilities  # noqa: E402

WEB = ROOT / "apps" / "web"


def test_every_ui_control_maps_to_a_server_capability():
    src = (WEB / "js" / "features.js").read_text(encoding="utf-8")
    caps = {c["id"]: c for c in capabilities()}
    wired = re.findall(r'capability:\s*"([^"]+)"', src)
    assert wired, "no controls found"
    for cid in wired:
        assert cid in caps, f"UI control bound to unknown capability {cid}"


def test_unsupported_features_are_never_available():
    caps = {c["id"]: c for c in capabilities()}
    for cid in ("replan.downtime", "connector.rest", "connector.erp",
                "hosting", "data.edit"):
        assert caps[cid]["status"] in ("unavailable", "disabled")
        assert caps[cid]["endpoint"] is None and caps[cid]["backend"] is None \
            or cid == "connector.rest"
    assert "not tested live" in caps["connector.rest"]["note"]
    assert "not tested live" in caps["connector.erp"]["note"]


def test_front_end_has_no_innerhtml_and_no_external_urls():
    for f in WEB.rglob("*"):
        if f.suffix in (".js", ".html", ".css") and "tests" not in f.parts \
                and "e2e" not in f.parts:
            text = f.read_text(encoding="utf-8")
            assert not re.search(r"\.(innerHTML|outerHTML)|insertAdjacentHTML|document\.write", text), f
            assert not re.search(r'https?://(?!www\.w3\.org)', text), f


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_unit_tests_pass():
    files = sorted(str(p) for p in (WEB / "tests").glob("*.test.mjs"))
    r = subprocess.run(["node", "--test", *files], capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


def test_ui_never_labels_reported_gap_as_proof():
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / "apps/web/js/views/plan.js").read_text()
    assert "Reported MIP gap" not in src
    assert "mip_gap" not in src  # only via describeGap, which labels it unverified
