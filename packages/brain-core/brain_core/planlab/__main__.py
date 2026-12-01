"""python -m brain_core.planlab --out DIR [--sha SHA]

Runs the whole plan lab on the synthetic demo plant and writes evidence:
tradeoff.{json,md}, explanation.json, runner_ups.{json,md}, replay.json,
repro.json, exchange/ (fake ERP/MES samples, plan export, work orders).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..exchange import (import_exchange, plan_to_exchange, validate_plan_export,
                        work_orders_csv, write_fake_samples)
from ..rolling.two_level import solve_window, validate_window_plan
from .explain import explain_structured, runner_ups
from .replay import crosscheck, replay_plan
from .repro import bucket_hash, plan_hash
from .runner import render_markdown
from .tradeoff import (DEMO_PARAMS, NOT_MODELED, demo_plant, department_views,
                       run_tradeoff_demo)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--sha", default="")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    wj = lambda name, obj: (out / name).write_text(json.dumps(obj, indent=1, default=str) + "\n")

    t = run_tradeoff_demo(code_sha=a.sha)
    wj("tradeoff.json", t)
    (out / "tradeoff.md").write_text(render_markdown(t) + "\n".join(["", "Not modeled:"] + [f"- {x}" for x in NOT_MODELED]) + "\n")

    wj("department_views.json", department_views())
    p = demo_plant()
    cap = float(p.day_capacity_minutes)
    hs, days = p.params.horizon_start, p.params.days
    plan = solve_window(p.factory, hs, days, cap, 0.15, 20.0, 5.0, seq_num_workers=1)
    probs, kp = validate_window_plan(p.factory, plan, cap)
    rep = replay_plan(p.factory, plan, cap)
    wj("explanation.json", explain_structured(p.factory, plan, cap))
    wj("replay.json", {"class": t["class"], "replay_kpis": rep["kpis"], "findings": rep["findings"],
                       "crosscheck": crosscheck(rep, kp, probs), "plan_hash": plan_hash(plan)})
    ru = runner_ups(p.factory, hs, days, cap, seed=DEMO_PARAMS["seed"], code_sha=a.sha, seq_num_workers=1)
    wj("runner_ups.json", ru)
    (out / "runner_ups.md").write_text(render_markdown(ru["report"]) + f"\nRanking (like-for-like): {ru['ranking_like_for_like']}\n{ru['note']}\n")
    runs = {}
    for label, nw in (("seq_num_workers_1", 1), ("engine_default_workers", None)):
        hs_ = []
        for _ in range(3):
            pl = solve_window(p.factory, hs, days, cap, 0.15, 20.0, 5.0, seq_num_workers=nw)
            hs_.append({"bucket_hash": bucket_hash(pl)[:12], "plan_hash": plan_hash(pl)[:12]})
        runs[label] = {"runs": hs_, "bucket_equal": len({r["bucket_hash"] for r in hs_}) == 1,
                       "plan_equal": len({r["plan_hash"] for r in hs_}) == 1}
    wj("repro.json", {"class": t["class"], "runs": runs,
                      "note": "3 solves each of the same input on this machine. Measured, not a guarantee; limit exits are not guaranteed repeatable."})
    ex = out / "exchange"
    names = write_fake_samples(p.factory, ex / "fake_erp_mes_in")
    imp = import_exchange(ex / "fake_erp_mes_in")
    exp = plan_to_exchange(p.factory, plan, cap, synthetic=True, cls=t["class"])
    wj("exchange/plan_export.json", exp)
    (ex / "mes_work_orders.csv").write_text(work_orders_csv(exp))
    wj("exchange/import_summary.json", {
        "files": names, "score": imp.report.score,
        "findings": [f.__dict__ for f in imp.report.findings + imp.exchange_findings],
        "items": len(imp.factory.items) if imp.factory else None,
        "demands": len(imp.factory.demands) if imp.factory else None,
        "export_schema_problems": validate_plan_export(exp)})
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
