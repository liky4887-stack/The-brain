from __future__ import annotations

import math
from dataclasses import dataclass, fields

LABEL = "synthetic assumptions, not evidence"

REQUIRED = ("changeover_hours_per_month", "cost_per_line_hour", "assumed_changeover_reduction_pct",
            "late_orders_per_month", "cost_per_late_order", "assumed_late_reduction_pct",
            "monthly_license_cost", "one_time_setup_cost")


@dataclass(frozen=True)
class RoiInputs:
    changeover_hours_per_month: float
    cost_per_line_hour: float
    assumed_changeover_reduction_pct: float
    late_orders_per_month: float
    cost_per_late_order: float
    assumed_late_reduction_pct: float
    monthly_license_cost: float
    one_time_setup_cost: float


def compute_roi(raw: dict) -> dict:
    """raw: the user's own numbers. Returns arithmetic only, always labelled.
    Missing, non-numeric, negative, non-finite or percentage-out-of-range inputs
    are reported as errors and no figure is produced."""
    errors = {}
    vals = {}
    for k in REQUIRED:
        v = raw.get(k)
        if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            errors[k] = "required: a finite number from the user's own assumptions"
        elif v < 0:
            errors[k] = "must be >= 0"
        elif k.endswith("_pct") and v > 100:
            errors[k] = "must be between 0 and 100"
        else:
            vals[k] = float(v)
    extra = sorted(set(raw) - set(f.name for f in fields(RoiInputs)))
    for k in extra:
        errors[k] = "unknown input"
    if errors:
        return {"label": LABEL, "ok": False, "errors": errors, "result": None}
    i = RoiInputs(**vals)
    chg_save = i.changeover_hours_per_month * i.cost_per_line_hour * i.assumed_changeover_reduction_pct / 100
    late_save = i.late_orders_per_month * i.cost_per_late_order * i.assumed_late_reduction_pct / 100
    gross = chg_save + late_save
    net = gross - i.monthly_license_cost
    payback = None if net <= 0 else i.one_time_setup_cost / net
    return {"label": LABEL, "ok": True, "errors": {},
            "inputs_echo": vals,
            "result": {"assumed_monthly_changeover_saving": chg_save,
                       "assumed_monthly_late_order_saving": late_save,
                       "assumed_monthly_gross": gross,
                       "assumed_monthly_net_of_license": net,
                       "assumed_payback_months": payback,
                       "payback_note": "none: net is zero or negative under these assumptions" if payback is None else ""},
            "disclaimer": ("Arithmetic on assumptions the user typed. It is not a measurement, a forecast or a "
                           "result of this engine. No customer outcome is implied.")}
