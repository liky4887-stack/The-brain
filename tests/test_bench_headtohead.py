"""CI coverage for benchmarks/headtohead (harness only; runs NO solver).

Checks: every harness script compiles; the pre-registered instance digests in
instances.json are reproduced by gen_instances.py for the cheap S class (a
changed generator or instance is detected); run order is well formed.
SYNTHETIC instances only."""
import json
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
H2H = ROOT / "benchmarks" / "headtohead"
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
sys.path.insert(0, str(H2H))


def test_all_harness_scripts_compile():
    scripts = sorted(H2H.glob("*.py"))
    assert scripts
    for p in scripts:
        py_compile.compile(str(p), doraise=True, cfile=str(Path("/tmp") / (p.name + "c")))


def test_s_class_digests_match_registered():
    import gen_instances as g
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    reg = json.loads((H2H / "instances.json").read_text())
    assert reg["label"] == "SYNTHETIC"
    by = {(r["class"], r["seed"]): r for r in reg["instances"]}
    spec = g.SETS["S"]
    for seed in spec["seeds"]:
        p = generate_fnb_factory(FnbParams(
            seed=seed, n_lines=spec["n_lines"], n_skus=spec["n_skus"], days=spec["days"],
            active_fraction=spec["active_fraction"], utilization=spec["utilization"],
            n_raw_materials=spec["n_raw_materials"], families=g.FAM))
        assert g.digest(p) == by[("S", seed)]["digest"], f"S-{seed} drifted"


def test_registered_instances_cover_all_sets():
    import gen_instances as g
    reg = json.loads((H2H / "instances.json").read_text())
    expect = {(c, s) for c, sp in g.SETS.items() for s in sp["seeds"]}
    assert {(r["class"], r["seed"]) for r in reg["instances"]} == expect


def test_runorder_is_wellformed_json():
    ro = json.loads((H2H / "runorder.json").read_text())
    assert ro
