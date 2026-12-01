"""Request models and input validation for the web API.

Bounds are WEB-LAYER guards against accidental huge requests; they are not
solver settings and do not change any engine default. Errors carry the field
name so the front end can show them next to the input."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

MAX_DAYS = 31
MAX_LIMIT_S = 300.0
MAX_ACTUAL_ROWS = 5000


class ValidationError(Exception):
    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def _num(body: dict, key: str, default: Any, errs: dict, lo: float,
         hi: float, integer: bool = False, required: bool = False) -> Any:
    if key not in body or body[key] is None or body[key] == "":
        if required:
            errs[key] = "required"
        return default
    v = body[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs[key] = "must be a number"
        return default
    if isinstance(v, float) and not math.isfinite(v):
        errs[key] = "must be finite"
        return default
    if integer and float(v) != int(v):
        errs[key] = "must be a whole number"
        return default
    if not lo <= v <= hi:
        errs[key] = f"must be between {lo:g} and {hi:g}"
        return default
    return int(v) if integer else float(v)


def _date(body: dict, key: str, errs: dict, required: bool) -> datetime | None:
    raw = body.get(key)
    if raw in (None, ""):
        if required:
            errs[key] = "required (ISO date, e.g. 2026-11-30)"
        return None
    if not isinstance(raw, str):
        errs[key] = "must be an ISO date string"
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        errs[key] = "not an ISO date (e.g. 2026-11-30)"
        return None


WEIGHT_KEYS = ("setup", "late", "early", "energy")
MAX_WEIGHT = 1_000_000.0


def _weights(raw: Any, errs: dict) -> dict | None:
    """Optional objective weights. Only the existing ObjectiveWeights fields
    setup/late/early/energy; no new objective terms. Unknown keys (e.g.
    cash_cycle) are rejected: cash cycle is a reported metric, not a weight."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        errs["weights"] = "must be an object"
        return None
    out: dict = {}
    for k, v in raw.items():
        if k not in WEIGHT_KEYS:
            errs[f"weights.{k}"] = (f"not a weight; allowed: {', '.join(WEIGHT_KEYS)}"
                                    + ("; cash cycle is a reported metric only" if "cash" in k else ""))
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            errs[f"weights.{k}"] = "must be a finite number"
        elif not 0.0 <= v <= MAX_WEIGHT:
            errs[f"weights.{k}"] = f"must be between 0 and {MAX_WEIGHT:g}"
        else:
            out[k] = float(v)
    return out if out else None


@dataclass
class PlanRequest:
    days: int
    cap_min: float
    bucket_time_s: float
    seq_time_s: float
    chg_allowance: float
    horizon_start: datetime | None
    weights: dict | None = None   # None = engine default weights, untouched


def parse_plan(body: dict, need_horizon: bool) -> PlanRequest:
    errs: dict[str, str] = {}
    days = _num(body, "days", None, errs, 1, MAX_DAYS, True, True)
    cap = _num(body, "cap_min", None, errs, 1, 1440, False, True)
    bt = _num(body, "bucket_time_s", 60.0, errs, 1, MAX_LIMIT_S)
    st = _num(body, "seq_time_s", 10.0, errs, 1, MAX_LIMIT_S)
    chg = _num(body, "chg_allowance", 0.15, errs, 0.0, 0.9)
    hs = _date(body, "horizon_start", errs, need_horizon)
    if errs:
        raise ValidationError(errs)
    weights = _weights(body.get("weights"), errs)
    if errs:
        raise ValidationError(errs)
    return PlanRequest(days, cap, bt, st, chg, hs, weights)


@dataclass
class ReplanRequest:
    as_of_day: int
    window_days: int
    cap_min: float
    bucket_time_s: float
    seq_time_s: float
    actuals: dict = field(default_factory=dict)


def parse_replan(body: dict, horizon_days: int) -> ReplanRequest:
    errs: dict[str, str] = {}
    as_of = _num(body, "as_of_day", None, errs, 1, MAX_DAYS, True, True)
    wd = _num(body, "window_days", None, errs, 1, MAX_DAYS, True, True)
    cap = _num(body, "cap_min", None, errs, 1, 1440, False, True)
    bt = _num(body, "bucket_time_s", 60.0, errs, 1, MAX_LIMIT_S)
    st = _num(body, "seq_time_s", 10.0, errs, 1, MAX_LIMIT_S)
    rows = body.get("actuals", [])
    actuals: dict = {}
    if not isinstance(rows, list):
        errs["actuals"] = "must be a list of {sku, day, qty}"
    elif len(rows) > MAX_ACTUAL_ROWS:
        errs["actuals"] = f"at most {MAX_ACTUAL_ROWS} rows"
    else:
        for i, r in enumerate(rows):
            if not isinstance(r, dict) or not isinstance(r.get("sku"), str) \
                    or not r["sku"]:
                errs[f"actuals[{i}]"] = "needs a non-empty sku"
                break
            q, d = r.get("qty"), r.get("day")
            if isinstance(q, bool) or not isinstance(q, (int, float)) \
                    or not math.isfinite(q) or q < 0:
                errs[f"actuals[{i}]"] = "qty must be a number >= 0"
                break
            if isinstance(d, bool) or not isinstance(d, int) or d < 0:
                errs[f"actuals[{i}]"] = "day must be a whole number >= 0"
                break
            if as_of is not None and d >= as_of:
                errs[f"actuals[{i}]"] = (
                    f"day {d} is not before as_of_day {as_of}")
                break
            actuals[(r["sku"], d)] = actuals.get((r["sku"], d), 0.0) + float(q)
    if as_of is not None and wd is not None and as_of + wd > horizon_days:
        errs["window_days"] = (f"as_of_day + window_days must not exceed the "
                               f"planned horizon ({horizon_days} days)")
    if errs:
        raise ValidationError(errs)
    return ReplanRequest(as_of, wd, cap, bt, st, actuals)


def parse_demo(body: dict) -> dict:
    errs: dict[str, str] = {}
    out = {
        "seed": _num(body, "seed", 3, errs, 0, 10_000, True),
        "n_lines": _num(body, "n_lines", 2, errs, 1, 6, True),
        "n_skus": _num(body, "n_skus", 12, errs, 2, 60, True),
        "days": _num(body, "days", 6, errs, 2, 14, True),
        "utilization": _num(body, "utilization", 0.5, errs, 0.1, 0.9),
    }
    if errs:
        raise ValidationError(errs)
    return out
