"""Cross-department trade-off demo on SYNTHETIC data.

Each "department" is only a different setting of the EXISTING objective
sliders (ObjectiveWeights fields) for the same synthetic plant. The demo
shows what changes in the validated KPIs when the priority changes. It is a
demonstration of the scenario runner, not a model of those departments:

- Sales      -> lateness slider high, changeover slider low
- Production -> changeover slider high
- Warehouse  -> earliness (stock held) slider high; stock held is a PROXY
                (early unit-days). No warehouse capacity or storage
                constraint exists in the engine.
- Finance    -> NOT MODELED. No cash-cycle or working-capital constraint
                exists in the engine; none is claimed.
"""

from __future__ import annotations

from ..synthetic import FnbParams, generate_fnb_factory
from .runner import ScenarioSpec, run_scenarios

DEMO_PARAMS = dict(seed=5, n_lines=3, n_skus=40, days=5, active_fraction=0.9,
                   utilization=0.8, n_raw_materials=4, families=("DAIRY", "BAKERY"))

DEPARTMENT_SCENARIOS = (
    ScenarioSpec("base (default weights)", {}, note="engine defaults"),
    ScenarioSpec("Sales first", {"late": 5000.0, "setup": 20.0}, note="lateness 5x, changeover 0.4x"),
    ScenarioSpec("Production first", {"setup": 400.0}, note="changeover weight 8x"),
    ScenarioSpec("Warehouse first (low stock)", {"early": 5.0},
                 note="earliness weight 5000x; stock held is a proxy only"),
)
CAPACITY_WHATIF = ScenarioSpec("what-if: capacity -10%", {}, 1296.0,
                               note="different input (capacity), not like-for-like")

NOT_MODELED = ("Finance / cash cycle: not modeled in the engine.",
               "Warehouse capacity: not modeled; early unit-days is only a proxy for stock held.",
               "Materials: BOM availability is not part of this comparison.")


def demo_plant():
    p = generate_fnb_factory(FnbParams(**DEMO_PARAMS))
    return p


def run_tradeoff_demo(*, bucket_time_s: float = 20.0, seq_time_s: float = 5.0,
                      code_sha: str = "",
                      seq_num_workers: int | None = 1) -> dict:
    p = demo_plant()
    specs = list(DEPARTMENT_SCENARIOS) + [CAPACITY_WHATIF]
    rep = run_scenarios(p.factory, p.params.horizon_start, p.params.days,
                        float(p.day_capacity_minutes), specs,
                        bucket_time_s=bucket_time_s, seq_time_s=seq_time_s,
                        seed=DEMO_PARAMS["seed"], code_sha=code_sha, label="SYNTHETIC",
                        seq_num_workers=seq_num_workers)
    rep["not_modeled"] = list(NOT_MODELED)
    return rep
