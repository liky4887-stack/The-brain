"""Plan explanation layer: binding constraints and runner-up scenarios.

Binding constraints are measured from the returned plan by the independent
replay (a line-day is binding when its replayed minutes are within the
documented tolerance of capacity). Runner-ups are MEASURED re-solves of the
same input with one stated change; they are alternatives found within the
time limit, not proofs that nothing better exists.
"""

from __future__ import annotations

from .replay import CAP_TOL, replay_plan
from .runner import ScenarioSpec, run_scenarios


def explain_structured(factory, plan, cap_min: float, inv0: dict | None = None) -> dict:
    rep = replay_plan(factory, plan, cap_min, inv0)
    per_ld: dict = {}
    for t in rep["timeline"]:
        k = (t["line"], t["day"])
        u = per_ld.setdefault(k, {"production_min": 0.0, "changeover_min": 0.0,
                                  "end_min": 0.0, "lots": 0})
        u["changeover_min"] += t["changeover_min"]
        u["production_min"] += t["qty"] and (t["end_min"] - t["start_min"])
        u["end_min"] = max(u["end_min"], t["end_min"])
        u["lots"] += 1
    binding, near = [], []
    for (line, day), u in sorted(per_ld.items()):
        row = {"line": line, "day": day, "used_min": round(u["end_min"], 2),
               "capacity_min": cap_min, "slack_min": round(cap_min - u["end_min"], 2),
               "production_min": round(u["production_min"], 2),
               "changeover_min": round(u["changeover_min"], 2), "lots": u["lots"]}
        if u["end_min"] >= cap_min - CAP_TOL:
            binding.append(row)
        elif u["end_min"] >= 0.95 * cap_min:
            near.append(row)
    total_chg = sum(u["changeover_min"] for u in per_ld.values())
    total_used = sum(u["end_min"] for u in per_ld.values())
    late = rep["late_orders"]
    return {
        "binding_line_days": binding,
        "near_binding_line_days_95pct": near,
        "changeover_share_of_used_minutes": (total_chg / total_used) if total_used else 0.0,
        "late_orders": late,
        "findings": rep["findings"],
        "statements": _statements(binding, near, late, total_chg, total_used, cap_min),
        "basis": "replayed from records and returned assignments; measured, not solver output",
        "not_covered": rep["not_replayed"],
    }


def _statements(binding, near, late, chg, used, cap):
    s = []
    if binding:
        s.append(f"{len(binding)} line-day(s) are full (within {CAP_TOL} min of {cap:.0f}): "
                 + ", ".join(f"{b['line']} day {b['day']}" for b in binding[:8])
                 + ("..." if len(binding) > 8 else "") + ". More could not fit there.")
    else:
        s.append("No line-day is full: capacity is not what limits this plan.")
    if near:
        s.append(f"{len(near)} more line-day(s) are above 95% of capacity.")
    if used:
        s.append(f"Changeovers use {100 * chg / used:.1f}% of the minutes used.")
    if late:
        s.append(f"{len(late)} order(s) are late or not covered in the window "
                 f"(see late_orders for item, due day, covered day).")
    else:
        s.append("Every order in the window is covered by its due day (replayed).")
    return s


DEFAULT_VARIANTS = (
    ScenarioSpec("changeovers x4", {"setup": 200.0}, note="setup weight 4x default"),
    ScenarioSpec("lateness x0.2", {"late": 200.0}, note="lateness weight 0.2x default"),
    ScenarioSpec("capacity +10%", {}, None, None, note="capacity raised 10% (different input, what-if)"),
)


def runner_ups(factory, horizon_start, days: int, cap_min: float, *,
               variants=None, bucket_time_s: float = 20.0, seq_time_s: float = 5.0,
               seed=None, code_sha: str = "", label: str = "SYNTHETIC",
               seq_num_workers: int | None = None) -> dict:
    """Base plan plus alternatives, ranked at the common proxy scale.

    Only like-for-like alternatives (same capacity) are ranked; the capacity
    what-if is listed separately. A runner-up is the best measured alternative
    found within the limits, not the proven second best."""
    vs = []
    for v in (variants or DEFAULT_VARIANTS):
        if v.name.startswith("capacity +10%") and v.cap_min is None:
            v = ScenarioSpec(v.name, v.weights, cap_min * 1.10, v.chg_allowance, v.note)
        vs.append(v)
    rep = run_scenarios(factory, horizon_start, days, cap_min,
                        [ScenarioSpec("base (default weights)")] + vs,
                        bucket_time_s=bucket_time_s, seq_time_s=seq_time_s,
                        seed=seed, code_sha=code_sha, label=label,
                        seq_num_workers=seq_num_workers)
    like = [r for r in rep["scenarios"] if r["input"]["like_for_like_with_base"]]
    ranked = sorted(like, key=lambda r: (r["kpis"]["proxy_cost"], r["name"]))
    whatif = [r for r in rep["scenarios"] if not r["input"]["like_for_like_with_base"]]
    return {"report": rep, "ranking_like_for_like": [r["name"] for r in ranked],
            "what_if_different_input": [r["name"] for r in whatif],
            "note": ("Ranking is by validator proxy cost at default weights, among scenarios with the same "
                     "capacity. 'Runner-up' = best measured alternative within the time limits, not a proven second best.")}
