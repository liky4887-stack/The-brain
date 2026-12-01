"""Pre-registered instance sets for the head-to-head protocol (see PROTOCOL.md).
Generates each synthetic factory from its pinned parameters and writes a content
digest, so any later change to an instance is detectable. Runs NO solver."""
import json, sys, platform
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
from brain_core.synthetic import FnbParams, generate_fnb_factory
from brain_core.planlab.repro import json_hash

FAM = ("DAIRY", "BAKERY")
SETS = {
    "S": dict(seeds=list(range(101, 111)), n_lines=2, n_skus=12, days=6, active_fraction=0.9, utilization=0.5, n_raw_materials=4),
    "M": dict(seeds=list(range(201, 211)), n_lines=4, n_skus=30, days=7, active_fraction=0.9, utilization=0.65, n_raw_materials=8),
    "L": dict(seeds=list(range(301, 306)), n_lines=6, n_skus=60, days=7, active_fraction=0.9, utilization=0.8, n_raw_materials=12),
}

def digest(p):
    f = p.factory
    return json_hash({
        "items": sorted((i.name, i.cost, i.unit) for i in f.items),
        "resources": sorted((r.name, r.efficiency, r.maximum, r.setup_matrix) for r in f.resources),
        "demands": sorted((d.name, d.item, d.due.isoformat(), d.quantity, d.priority) for d in f.demands),
        "buffers": sorted((b.item, b.location, b.onhand) for b in f.buffers),
        "cap": p.day_capacity_minutes})

def main(out):
    rows = []
    for cls, spec in SETS.items():
        for seed in spec["seeds"]:
            p = generate_fnb_factory(FnbParams(seed=seed, n_lines=spec["n_lines"], n_skus=spec["n_skus"], days=spec["days"],
                                               active_fraction=spec["active_fraction"], utilization=spec["utilization"],
                                               n_raw_materials=spec["n_raw_materials"], families=FAM))
            rows.append({"class": cls, "seed": seed, "days": spec["days"], "lines": spec["n_lines"], "skus": spec["n_skus"],
                         "orders": len(p.factory.demands), "day_capacity_min": p.day_capacity_minutes, "digest": digest(p)})
    Path(out).write_text(json.dumps({"label": "SYNTHETIC", "family_subset": list(FAM), "instances": rows}, indent=1))
    print(len(rows), "instances written to", out)

if __name__ == "__main__":
    main(sys.argv[1])
