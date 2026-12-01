"""Scenario runner and comparison report.

Each scenario = a name plus overrides on the SAME base input. It is solved
with solve_window exactly as it is (only the scenario's own ObjectiveWeights,
capacity and changeover allowance are passed), validated by
validate_window_plan, replayed by the independent simulator, and hashed.

Honesty rules in the report:
- Every row carries its class: scenario input (weights, capacity, allowance),
  limits, seed, machine, concurrency, code SHA when given.
- KPIs are compared at ONE common scale: the validator's proxy_cost uses the
  DEFAULT weights, not each scenario's own sliders. Scenarios that change
  capacity are a different input, not a like-for-like row: they are flagged
  "what-if (different capacity)" and their deltas are information, not a
  ranking against the others.
- Solver statuses are shown as returned. Only a status string that says
  optimal AND a consistent check can be called "solver says optimal, check
  consistent"; the gap is shown as "not computed" (the window result does not
  carry it) and the solver-reported gap is never used.
- Timing is wall time of this run on this machine; it is not comparable
  across machines.
"""

from __future__ import annotations

import os
from typing import Any
import platform
import time
from dataclasses import dataclass, field, replace
from datetime import datetime

from ..rolling.two_level import (DEFAULT_CHG_ALLOWANCE, DEFAULT_WEIGHTS,
                                 ObjectiveWeights, solve_window,
                                 validate_window_plan)
from .replay import crosscheck, replay_plan
from .repro import json_hash, plan_hash

WEIGHT_FIELDS = ("setup", "late", "early", "energy", "safety_weight")


@dataclass(frozen=True)
class ScenarioSpec:
    name: str
    weights: dict = field(default_factory=dict)   # overrides of ObjectiveWeights fields
    cap_min: float | None = None                  # None = base capacity
    chg_allowance: float | None = None
    note: str = ""

    def objective_weights(self) -> ObjectiveWeights:
        bad = set(self.weights) - set(WEIGHT_FIELDS)
        if bad:
            raise ValueError(f"unknown weight fields {sorted(bad)}; "
                             f"allowed {WEIGHT_FIELDS}")
        return replace(DEFAULT_WEIGHTS, **self.weights)


def machine_class() -> dict:
    return {"machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(), "concurrency": 1}


def _solver_view(plan) -> dict:
    b = plan.bucket
    return {"bucket_status": b.status if b else None,
            "status_consistency": b.status_consistency if b else None,
            "sequencing_status": plan.seq_status,
            "gap_from_returned_plan": "not computed",
            "solver_reported_gap_unverified": b.mip_gap if b else None}


def run_scenarios(factory, horizon_start: datetime, days: int, base_cap_min: float,
                  specs: list[ScenarioSpec], *, bucket_time_s: float = 20.0,
                  seq_time_s: float = 5.0, seed=None, code_sha: str = "",
                  label: str = "SYNTHETIC",
                  seq_num_workers: int | None = None) -> dict:
    """Solve and report. The first spec is the base case for deltas."""
    if not specs:
        raise ValueError("need at least one scenario")
    names = [s.name for s in specs]
    if len(set(names)) != len(names):
        raise ValueError("scenario names must be unique")
    rows: list[dict[str, Any]] = []
    for sp in specs:
        cap = base_cap_min if sp.cap_min is None else sp.cap_min
        chg = DEFAULT_CHG_ALLOWANCE if sp.chg_allowance is None else sp.chg_allowance
        w = sp.objective_weights()
        t0 = time.monotonic()
        plan = solve_window(factory, horizon_start, days, cap, chg,
                            bucket_time_s, seq_time_s, weights=w,
                            seq_num_workers=seq_num_workers)
        wall = time.monotonic() - t0
        problems, kpis = validate_window_plan(factory, plan, cap)
        rep = replay_plan(factory, plan, cap)
        xc = crosscheck(rep, kpis, problems)
        rows.append({
            "name": sp.name, "note": sp.note,
            "input": {"weights": {f: getattr(w, f) for f in WEIGHT_FIELDS},
                      "cap_min": cap, "chg_allowance": chg,
                      "like_for_like_with_base": cap == base_cap_min},
            "solver": _solver_view(plan),
            "kpis": {k: kpis[k] for k in ("changeover_minutes", "setups",
                                          "backlog_units_end", "backlog_unit_days",
                                          "early_unit_days", "production_minutes",
                                          "energy_proxy", "proxy_cost")},
            "validator_problems": list(problems),
            "replay": {"findings": rep["findings"], "late_orders": len(rep["late_orders"]),
                       "crosscheck": xc},
            "plan_hash": plan_hash(plan),
            "wall_seconds": round(wall, 2),
            # Self-contained record: one row can be read alone (item 5).
            "record": {"scenario": sp.name, "data": label, "seed": seed, "days": days,
                       "bucket_time_limit_s": bucket_time_s,
                       "sequencing_time_limit_s": seq_time_s,
                       "seq_num_workers": ("engine default" if seq_num_workers is None
                                           else seq_num_workers),
                       "code_sha": code_sha or "not given", **machine_class(),
                       "bucket_status_as_returned": plan.bucket.status if plan.bucket else None,
                       "sequencing_status_as_returned": plan.seq_status,
                       "metrics": "see kpis"},
        })
    base = rows[0]
    for r in rows:
        r["delta_vs_base"] = {k: r["kpis"][k] - base["kpis"][k]
                              for k in ("changeover_minutes", "setups",
                                        "backlog_units_end", "backlog_unit_days",
                                        "early_unit_days", "proxy_cost")}
    cls = {"data": label, "seed": seed, "days": days, "base_cap_min": base_cap_min,
           "bucket_time_limit_s": bucket_time_s, "sequencing_time_limit_s": seq_time_s,
           "seq_num_workers": ("engine default" if seq_num_workers is None else seq_num_workers),
           "code_sha": code_sha or "not given", **machine_class(),
           "kpi_scale": "validator proxy at DEFAULT weights (common scale)"}
    report = {"class": cls, "scenarios": rows}
    report["content_hash"] = json_hash(_stable(report))
    return report


def _stable(report: dict) -> dict:
    """Report without wall time, for reproducibility hashing."""
    return {"scenarios": [{k: v for k, v in r.items() if k not in ("wall_seconds", "record")}
                          for r in report["scenarios"]]}


def render_markdown(report: dict) -> str:
    c = report["class"]
    out = [f"# Scenario comparison ({c['data']} data)", "",
           "Class: " + "; ".join(f"{k}={v}" for k, v in c.items()), ""]
    out += ["| Scenario | like-for-like | setups | changeover min | late units end | backlog unit-days | early unit-days | proxy cost | bucket status | consistency | replay=validator | plan hash |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in report["scenarios"]:
        k, s = r["kpis"], r["solver"]
        xc = r["replay"]["crosscheck"]
        agree = "yes" if xc["kpis_all_match"] and xc["problem_verdict_agrees"] else "NO"
        out.append(f"| {r['name']} | {'yes' if r['input']['like_for_like_with_base'] else 'what-if (different capacity)'} "
                   f"| {k['setups']} | {k['changeover_minutes']:.0f} | {k['backlog_units_end']:.0f} "
                   f"| {k['backlog_unit_days']:.0f} | {k['early_unit_days']:.0f} | {k['proxy_cost']:.0f} "
                   f"| {s['bucket_status']} | {s['status_consistency']} | {agree} | {r['plan_hash'][:10]} |")
    out += ["", "Deltas vs the first scenario (base):", "",
            "| Scenario | d setups | d changeover min | d late units | d backlog unit-days | d proxy cost |",
            "|---|---|---|---|---|---|"]
    for r in report["scenarios"][1:]:
        d = r["delta_vs_base"]
        out.append(f"| {r['name']} | {d['setups']:+.0f} | {d['changeover_minutes']:+.0f} | "
                   f"{d['backlog_units_end']:+.0f} | {d['backlog_unit_days']:+.0f} | {d['proxy_cost']:+.0f} |")
    out += ["", "Per-row record (seed, limits, machine, SHA, statuses as returned):", "",
            "| Scenario | seed | bucket limit s | seq limit s | workers | SHA | machine | bucket status | sequencing status |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in report["scenarios"]:
        q = r.get("record")
        if q:
            out.append(f"| {q['scenario']} | {q['seed']} | {q['bucket_time_limit_s']} | "
                       f"{q['sequencing_time_limit_s']} | {q['seq_num_workers']} | {q['code_sha']} | "
                       f"{q['machine']} | {q['bucket_status_as_returned']} | {q['sequencing_status_as_returned']} |")
    out += ["", "Inputs per scenario:", ""]
    for r in report["scenarios"]:
        i = r["input"]
        out.append(f"- {r['name']}: weights {i['weights']}, capacity {i['cap_min']:.0f} min, "
                   f"changeover allowance {i['chg_allowance']}" + (f". {r['note']}" if r["note"] else ""))
    out += ["", "Notes:",
            "- Statuses are the solver's strings as returned. Gap from the returned plan: not computed "
            "(the window result does not carry the dual bound). The solver-reported gap is unverified and not used.",
            "- KPIs use one common scale (default proxy weights). A scenario's own weights shape its plan; "
            "they do not change how it is scored here.",
            "- A limit exit means not proven within the limit. Nothing here claims optimality unless stated by the solver and the consistency check.",
            "- Timing and plan hashes are from this machine and run only."]
    return "\n".join(out) + "\n"


def write_report(report: dict, out_dir: str, stem: str = "scenarios") -> dict:
    """Write <stem>.json and <stem>.md. Returns the two paths."""
    import json
    os.makedirs(out_dir, exist_ok=True)
    jp, mp = os.path.join(out_dir, stem + ".json"), os.path.join(out_dir, stem + ".md")
    with open(jp, "w") as f:
        json.dump(report, f, indent=2, sort_keys=True, default=str)
    with open(mp, "w") as f:
        f.write(render_markdown(report))
    return {"json": jp, "markdown": mp}
