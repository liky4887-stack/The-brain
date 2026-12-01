"""G9 replan measurement on SYNTHETIC plants (docs/G9-REPLAN.md).

Scenario: the base plan is solved for the whole horizon; execution then
makes only `frac` of the planned quantity on days < K. Three strategies are
scored with the SAME evaluator (evaluate_execution):
  keep   : future days follow the old plan unchanged
  naive  : future days follow the old plan, and the unmet units are added to
           the SAME SKU on day K (no capacity check: it can be infeasible)
  replan : brain_core.replan.replan from the actual state (validated)
Not a real-plant result. Prints one JSON row per (seed, frac).
"""
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.replan import Actuals, evaluate_execution, replan  # noqa: E402
from brain_core.rolling import solve_window  # noqa: E402
from brain_core.synthetic import FnbParams, generate_fnb_factory  # noqa: E402

DAYS, K = 6, 2
BUCKET_S, SEQ_S = 20, 5


def main() -> None:
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                         text=True).stdout.strip()
    for util in (0.5, 0.8):
        for seed in range(1, 6):
            for frac in (0.5, 0.8):
                p = generate_fnb_factory(FnbParams(
                    seed=seed, n_lines=2, n_skus=12, days=DAYS,
                    active_fraction=0.9, utilization=util, n_raw_materials=4,
                    families=("DAIRY", "BAKERY")))
                h0, cap = p.params.horizon_start, p.day_capacity_minutes
                base = solve_window(p.factory, h0, DAYS, cap,
                                    bucket_time_s=BUCKET_S, seq_time_s=SEQ_S)
                row = {"sha": sha, "machine": platform.node(), "seed": seed,
                       "utilization": util, "frac": frac, "K": K,
                       "limits_s": [BUCKET_S, SEQ_S],
                       "class": "synthetic fnb 2 lines 12 skus 6 days",
                       "base_status": base.seq_status,
                       "base_problems": len(base.problems)}
                if base.problems:
                    row["skipped"] = "base plan has findings"
                    print(json.dumps(row))
                    continue
                planned: dict = {}
                for a in base.assignments:
                    planned[(a.sku, a.day)] = planned.get((a.sku, a.day), 0.0) + a.qty
                actual = {k: q * frac for k, q in planned.items() if k[1] < K}
                future = {k: q for k, q in planned.items() if k[1] >= K}
                keep = {**actual, **future}
                naive = dict(keep)
                for (s, d), q in planned.items():
                    if d < K:
                        naive[(s, K)] = naive.get((s, K), 0.0) + q * (1 - frac)
                t = time.time()
                res = replan(p.factory, h0, K, Actuals(actual), DAYS - K, cap,
                             bucket_time_s=BUCKET_S, seq_time_s=SEQ_S)
                rep = dict(actual)
                for a in res.plan.assignments:
                    rep[(a.sku, a.day)] = rep.get((a.sku, a.day), 0.0) + a.qty
                for name, prod in (("keep", keep), ("naive", naive), ("replan", rep)):
                    o = evaluate_execution(p.factory, h0, DAYS, prod)
                    row[name] = {"backlog_units_end": round(o.backlog_units_end, 1),
                                 "backlog_unit_days": round(o.backlog_unit_days, 1),
                                 "early_unit_days": round(o.early_unit_days, 1)}
                row["replan_findings"] = len(res.plan.problems) + len(res.validator_problems)
                row["replan_wall_s"] = round(time.time() - t, 1)
                print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
