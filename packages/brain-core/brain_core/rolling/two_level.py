"""Two-level rolling-window solve: MILP buckets, then CP-SAT sequencing.

Level 1 (buckets, HiGHS via solvers/highs_mip.py): assigns production
quantities to (SKU, day, eligible line) over a window of days. One
setup binary per SKU-day, cumulative coverage constraints with explicit
lateness variables, earliness variables as holding cost (unit-days).
Capacity per line-day is reduced by a measured changeover allowance:
exact changeovers are sequence-dependent and only known after
sequencing, so the bucket level plans against an allowance and the
sequencing level checks the truth. An allowance miss is reported,
never hidden (honesty rules).

Level 2 (sequencing, CP-SAT): per line-day, the lots assigned by
level 1 are sequenced with the exact setup matrix via a circuit model
(minimize total changeover; hard capacity on production + changeover
minutes). Tens of lots per line-day: exact and fast.

Rolling driver: solve the window, freeze the first `freeze_days`,
net inventory/backorders per SKU, roll forward. The product's cadence
is a weekly plan (freeze_days=7); freeze_days=1 is a daily replan.

Bounds and honesty: the bucket MILP relaxes capacity (allowance) and
approximates changeovers by a setup count, so its objective is a lower
bound on the true sequenced proxy cost; the reported gap compares the
recomputed plan cost (same weights) against that bound and is labeled
as such. Solver statuses are never taken on faith: validate_window_plan
and validate_full_run recompute everything from the returned
assignments and the records alone.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np
from scipy.sparse import coo_matrix

from ..records.models import Factory
from ..solvers.highs_mip import MIP, solve_mip

SETUP_W = 50.0      # one SKU-day setup ~ a campaign break
LATE_W = 1000.0     # one unit late one day: avoid whenever possible
EARLY_W = 0.001     # one unit held one day: tie-breaks front-loading


@dataclass(frozen=True)
class ObjectiveWeights:
    """The objective sliders (Stage 3): what the planner cares about.

    setup: per SKU-day campaign-break cost (the changeovers slider).
    late: per unit-day lateness (the on-time slider).
    early: per unit-day earliness (inventory aversion).
    energy: per production-minute weight, scaled per line by
        (2 - efficiency) - a documented PROXY: the records carry
        line efficiency, not power draw, so "energy" here means
        "prefer the efficient lines".
    priority_weighting: opt-in (default False, objective unchanged).
        Scales each SKU's lateness weight by its quantity-weighted
        demand priority factor (frePPLe convention, lower number =
        more important): factor(p) = (1 + pmin) / (1 + p), where pmin
        is the lowest priority number among the window's demands, so
        the most important demand keeps weight `late` and every
        factor is in (0, 1]. All priorities equal gives factor 1 for
        every SKU, i.e. the unchanged objective. Resolution is per
        SKU: demands of one SKU share one weight (the bucket model
        aggregates demand per SKU-day). The mapping 1/(1+p) is a
        judgment, not a measured calibration.
    enforce_maxlateness: opt-in (default False). A demand with
        maxlateness m must be covered by due day + ceil(m / 1 day)
        (hard bound, FIFO per SKU). A window that cannot meet it is
        reported infeasible, never silently late. Demands carried
        into a later rolling window as backlog lose their bound there
        (backlog is folded into day-0 demand), a documented limit.
    safety_weight: opt-in (default 0.0 = no safety-stock term, model
        bit-identical). When > 0, each active SKU's Buffer.minimum
        (records) is a soft target: a shortfall variable sh[s,t] >=
        cum demand + minimum - inv0 - cum production, priced at
        safety_weight per unit-day. Soft, so it never makes a window
        infeasible. SKUs without demand in the window are not active
        and get no term (documented limit). The earliness term still
        prices stock above demand at `early`, so safety_weight should
        exceed `early` to hold stock.
    """
    setup: float = SETUP_W
    late: float = LATE_W
    early: float = EARLY_W
    energy: float = 0.0
    priority_weighting: bool = False
    enforce_maxlateness: bool = False
    safety_weight: float = 0.0


DEFAULT_WEIGHTS = ObjectiveWeights()
DEFAULT_CHG_ALLOWANCE = 0.15  # share of line-day reserved for changeovers

MAX_DAY_REPAIRS = 4   # evictions per infeasible day before reporting
DENSE_DAY_CHUNKS = 110   # measured: UNKNOWNs at 121-124 chunks
# (fc9f56ec5ce7), none at <=110 in 249,179 assignments
DENSE_DAY_BUDGET_S = 300.0
DENSE_DAY_MAX_S = 600.0
# very dense days (registry fc9f56ec5ce7, recurrence): plant 2245 w1d5 has
# 139 chunks and stayed UNKNOWN at 600 s (CI) and at 1800 s (repro): more
# wall time does not decide it reliably. Structural change: no long
# escalation; a reproducible deterministic-time exact attempt, then
# fix-and-optimize with growing pin fractions (the restriction is
# always reported through notes).
VERY_DENSE_DAY_CHUNKS = 130
VERY_DENSE_DAY_BUDGET_S = 120.0
VERY_DENSE_DAY_MAX_S = 120.0
VERY_DENSE_PIN_FRACTIONS = (0.25, 0.5, 1.0)
# Reproducible bucket stage: when set (None = unchanged behaviour), the
# bucket MIP also stops at this many B&B nodes (HiGHS, single thread:
# deterministic); the wall time_limit stays as the safety net. Wall-time
# stops hand a different day mix to the day models on each run (seen on
# plant 2245: 332 vs 329 setups), so a gate that needs repeatable
# results sets this.
BUCKET_NODE_LIMIT: int | None = None


def _min_incoming_changeover(factory: Factory) -> dict:
    """state -> smallest non-self changeover into it across all setup
    matrices (minutes). Allergen-class states surface as high values.
    """
    out: dict[str, float] = {}
    for mtx in factory.setup_matrices:
        for r in mtx.rules:
            minutes = r.duration.total_seconds() / 60.0
            cur = out.get(r.to_setup)
            if cur is None or minutes < cur:
                out[r.to_setup] = minutes
    return out
_EPS = timedelta(microseconds=1)


@dataclass(frozen=True)
class LotAssignment:
    line: str
    day: int                # absolute day index from the run's horizon
    sku: str
    qty: float
    seq_pos: int            # 0-based position on the line-day
    chg_from_prev_min: float
    # minute of the day the lot starts, measured by the stage-3b
    # precedence model; -1 = not measured (link_bom off or no same-day
    # BOM need that day)
    start_min: float = -1.0


@dataclass(frozen=True)
class BucketResult:
    status: str
    objective: float | None  # recomputed from x; None when unsolved
    mip_gap: float | None
    qty: dict                # (sku, day, line) -> float, nonzero only
    skipped_future_demands: int
    n_binaries: int
    n_vars: int
    n_rows: int = 0  # model-size provenance for scale evidence
    # report-only (solve_mip check): "consistent" | "optimal-inconsistent" |
    # "not-checked" | None (not from solve_mip). Not part of equality/repr.
    status_consistency: str | None = field(default=None, compare=False,
                                           repr=False)


@dataclass
class WindowPlan:
    horizon_start: datetime
    days: int
    assignments: list[LotAssignment]
    bucket: BucketResult | None
    seq_status: str
    kpis: dict = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


LINKING_M_VERSIONS = ("v1", "v2", "v3")


def linking_m_version() -> str:
    """Model version of the setup-linking M (env BRAIN_LINKING_M, default
    v1 = the M every number published before 2026-11-27 used).
      v1  M = min(cap_eff * rate, total demand + 1): ONE line-day of
          capacity, although the linking row sums x over ALL eligible
          lines, so a SKU eligible on 3 lines could not use more than
          one line-day per day (measured: 104,422 demanded, 47,465
          delivered with 3 lines idle enough to make all of it).
      v2  M = min(sum over eligible lines of cap_eff_l * rate_l,
          total demand + 1): the true per-line sum, still tight.
      v3  same M as v2 (so the validator accepts the same plans) PLUS the
          extended (facility-location) reformulation of the demand
          coverage: w[s,tau,u] = share of the demand due on day u produced
          on day tau, w <= y[s,tau]. It replaces the cumulative coverage
          and earliness rows and is an EXACT reformulation of the same
          integer problem (same optimum) with a tighter LP. Needs inv0 and
          extra_due_day0 empty (monolith / fresh window); otherwise
          NotImplementedError. LABELLED TEST, never default.
    Numbers of different versions are never compared (the version is in
    the run manifest and the regression class key)."""
    import os
    v = os.environ.get("BRAIN_LINKING_M", "v1")
    if v not in LINKING_M_VERSIONS:
        raise ValueError(f"BRAIN_LINKING_M={v!r}; expected one of "
                         f"{LINKING_M_VERSIONS}")
    return v


def linking_m(sku_entry, cap_eff: float, total_demand: float,
              version: str | None = None, line_cap: dict | None = None
              ) -> float:
    """sku_entry = (rate per minute, [eligible lines], setup state).
    line_cap: optional per-line effective minutes (default cap_eff for
    every line)."""
    rate, lines = sku_entry[0], sku_entry[1]
    version = version or linking_m_version()
    if version == "v1":
        return min(cap_eff * rate, total_demand + 1.0)
    per_line = sum((line_cap or {}).get(l, cap_eff) * rate for l in lines)
    return min(per_line, total_demand + 1.0)


def due_day(due: datetime, horizon_start: datetime) -> int:
    """Day index whose END is `due`: due at midnight ending day d -> d.

    Demands are due at the end of a production day; production during
    day d may serve dues ending day d. The microsecond epsilon maps a
    midnight due to the day it closes, not the day it opens.
    """
    return (due - horizon_start - _EPS).days


def _sku_data(factory: Factory) -> dict:
    """sku -> (rate_per_min, [eligible lines], setup state). Records only."""
    out = {}
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        if not produced or op.duration_per <= timedelta(0):
            continue
        rate = 1.0 / (op.duration_per.total_seconds() / 60.0)
        # de-duplicate, keep order: a plant generated with 2 lines lists
        # every line twice, which orphaned MIP columns and doubled the
        # coefficients of x in the coverage / link rows (found 2026-11-26
        # by the brute-force fix-test of the monolith probe)
        lines = list(dict.fromkeys(ld.resource for ld in op.loads))
        state = next((ld.setup for ld in op.loads if ld.setup), None)
        out[produced[0]] = (rate, lines, state)
    return out


def _recipe_data(factory: Factory) -> dict:
    """sku -> {raw material: units consumed per unit produced}. Records
    only; the per-day shared supplier pools price these."""
    out = {}
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        consumed = {m.item: -m.quantity for m in op.materials
                    if m.quantity < 0}
        if produced and consumed:
            out[produced[0]] = consumed
    return out


def build_bucket_mip(factory: Factory, horizon_start: datetime, days: int,
                     cap_min: float, chg_allowance: float,
                     inv0: dict | None = None,
                     extra_due_day0: dict | None = None,
                     cap_override: dict | None = None,
                     weights: ObjectiveWeights = DEFAULT_WEIGHTS,
                     unit_cost_extra: dict | None = None,
                     mat_cap: dict | None = None,
                     lab_cap: dict | None = None,
                     shelf_days: dict | None = None,
                     link_bom: bool = False,
                     bom_lead_days: int = 0,
                     cap_min_by_line: dict | None = None
                     ) -> tuple[MIP, dict]:
    """Assemble the level-1 MIP over [horizon_start, +days).

    Demands due outside the window are skipped and counted (rolling
    windows re-encounter them later; pre-window dues must already be
    folded into inv0 / extra_due_day0 by the rolling driver).

    link_bom (F3 stage 2, opt-in, default False = bit-identical):
    intermediates (produced here and consumed by another operation,
    found transitively from demanded SKUs) get production/setup
    variables and cumulative per-day balance rows: production of the
    intermediate plus its inv0 must cover the consumption of every
    modelled parent, same-day (the records carry no cross-day lead
    time). Cyclic BOMs raise ValueError; linking-M v3 rejects the
    combination. The rolling driver does not pass link_bom yet - the
    day-sequencing level and window rolling are stage 3; the stage-2
    surface is build_bucket_mip / solve_buckets directly.
    """
    sku = _sku_data(factory)
    inv0 = inv0 or {}
    back0 = extra_due_day0 or {}
    dem: dict[str, list[float]] = {}
    skipped = 0
    dem_meta: list[tuple] = []   # (sku, due day, qty, priority, maxlateness)
    for d in factory.demands:
        day = due_day(d.due, horizon_start)
        if not (0 <= day < days):
            skipped += 1
            continue
        dem.setdefault(d.item, [0.0] * days)[day] += d.quantity
        dem_meta.append((d.item, day, d.quantity, d.priority, d.maxlateness))
    for s, q in back0.items():
        dem.setdefault(s, [0.0] * days)[0] += q
    active = sorted(s for s, ds in dem.items()
                    if s in sku and sum(ds) > inv0.get(s, 0.0) - 1e-9)
    # F3 stage 2 (opt-in link_bom): intermediates - items an operation
    # produces here and another operation consumes - get production and
    # setup variables and per-day material-balance rows linking their
    # production to the consumption of every modelled parent. Default
    # off: with link_bom False, inter is empty and planned == active,
    # leaving the model bit-identical.
    if bom_lead_days < 0:
        raise ValueError("bom_lead_days must be >= 0")
    if bom_lead_days and not link_bom:
        raise ValueError("bom_lead_days requires link_bom")
    inter: list[str] = []
    req_bom: dict[str, float] = {}
    parents: dict = {}
    if link_bom:
        recipes: dict = {}
        for op in factory.operations:
            produced = [m.item for m in op.materials if m.quantity > 0]
            consumed = {m.item: -m.quantity for m in op.materials
                        if m.quantity < 0}
            if not produced:
                continue
            recipes.setdefault(produced[0], {}).update(consumed)
            for item, ratio in consumed.items():
                parents.setdefault(item, []).append((produced[0], ratio))
        seen: set = set()
        stack = list(active)
        while stack:
            cur = stack.pop()
            for item in recipes.get(cur, {}):
                if item in sku and item not in seen:
                    seen.add(item)
                    inter.append(item)
                    stack.append(item)
        inter.sort()
        from .bom_explosion import bom_structure as _bom_structure
        _bom = _bom_structure(factory)
        if _bom.cycles:
            raise ValueError(
                f"link_bom: cyclic BOM through {sorted(_bom.cycles)}; "
                "linked planning of cyclic structures is not supported")
        req_bom = {s: sum(dem[s]) for s in active}
        for lvl in range(1, max((_bom.levels.get(i, 0) for i in inter),
                                default=0) + 1):
            for i in inter:
                if _bom.levels.get(i) != lvl:
                    continue
                req_bom[i] = sum(ratio * req_bom.get(p, 0.0)
                                 for p, ratio in parents.get(i, []))
    planned = active + inter
    lines = sorted({l for s in planned for l in sku[s][1]})
    cap_eff = cap_min * (1.0 - chg_allowance)
    # F6 (opt-in, default None = bit-identical): per-line daily
    # capacity in minutes. Lines missing from the dict keep cap_min;
    # unknown line names are rejected (typo guard).
    cap_eff_l: dict = {}
    if cap_min_by_line:
        known = {r.name for r in factory.resources}
        extra = sorted(set(cap_min_by_line) - known)
        if extra:
            raise ValueError(f"cap_min_by_line: unknown lines {extra}")
        cap_eff_l = {l: v * (1.0 - chg_allowance)
                     for l, v in cap_min_by_line.items()}

    v3 = linking_m_version() == "v3"
    dem3: dict[str, list[float]] = {}
    if v3:
        if (weights.priority_weighting or weights.enforce_maxlateness
                or weights.safety_weight > 0 or shelf_days or link_bom):
            raise NotImplementedError(
                "linking-M v3 does not combine with priority_weighting, "
                "enforce_maxlateness, safety_weight, shelf_days or "
                "link_bom")
        # opening stock serves the earliest demand first (FIFO, the order
        # the cumulative rows use); the demand left over is what
        # production must cover. Backlog (extra_due_day0) is already in
        # dem[s][0]. The opening-stock holding charge is a constant, so
        # it does not move the argmin; the returned objective is
        # recomputed from the assignment anyway.
        for s in active:
            left = inv0.get(s, 0.0)
            red = list(dem[s])
            for u in range(days):
                use = min(left, red[u])
                red[u] -= use
                left -= use
            dem3[s] = red
    xidx, yidx, loidx, eidx = {}, {}, {}, {}
    active_set = set(active)
    n = 0
    for s in planned:
        for t in range(days):
            for l in sku[s][1]:
                xidx[(s, t, l)] = n; n += 1
    for s in planned:
        for t in range(days):
            yidx[(s, t)] = n; n += 1
            if s in active_set:   # lateness/earliness need a demand
                loidx[(s, t)] = n; n += 1
                eidx[(s, t)] = n; n += 1
    sidx = {}
    ss_min: dict[str, float] = {}
    if weights.safety_weight > 0:
        for b in factory.buffers:
            ss_min[b.item] = ss_min.get(b.item, 0.0) + b.minimum
        for s in active:
            if ss_min.get(s, 0.0) > 0:
                for t in range(days):
                    sidx[(s, t)] = n; n += 1
    widx, wun = {}, {}
    if v3:
        # w[s,tau,u]: share of the demand due on day u produced on day tau;
        # wun[s,u]: share never produced inside the window
        for s in active:
            for u in range(days):
                if dem3[s][u] > 0:
                    for tau in range(days):
                        widx[(s, tau, u)] = n; n += 1
                    wun[(s, u)] = n; n += 1
    n_vars = n

    eff = {r.name: r.efficiency for r in factory.resources}
    c = np.zeros(n_vars)
    for j in yidx.values():
        c[j] = weights.setup
    if not v3:
        for j in loidx.values():
            c[j] = weights.late
        if weights.priority_weighting and dem_meta:
            pmin = min(m[3] for m in dem_meta)
            num: dict[str, float] = {}
            den: dict[str, float] = {}
            for (s_, _day, q_, p_, _ml) in dem_meta:
                num[s_] = num.get(s_, 0.0) + q_ * (1.0 + pmin) / (1.0 + p_)
                den[s_] = den.get(s_, 0.0) + q_
            for (s_, t_), j in loidx.items():
                if s_ in num:
                    c[j] = weights.late * num[s_] / den[s_]
        for j in eidx.values():
            c[j] = weights.early
        for j in sidx.values():
            c[j] = weights.safety_weight
    else:
        # FIFO transport costs: a unit due on day u produced on day tau
        # costs late*(tau-u) days if tau > u, early*(u-tau) days if tau < u;
        # never produced costs late*(days-u) (the model's cumulative
        # shortfall charge on every remaining day)
        for (s, tau, u), j in widx.items():
            d = dem3[s][u]  # type: ignore[assignment]
            c[j] = d * (weights.late * (tau - u) if tau > u  # type: ignore[operator]
                        else weights.early * (u - tau))
        for (s, u), j in wun.items():
            c[j] = dem3[s][u] * weights.late * (days - u)
    if weights.energy:
        for (s, t, l), j in xidx.items():
            c[j] = weights.energy * (2.0 - eff.get(l, 1.0)) / sku[s][0]
    # Lagrangian link prices (Phase D): per-unit penalty on sku-day
    # production, from shared-pool multipliers. Linear, exact.
    if unit_cost_extra:
        for (s, t, l), j in xidx.items():
            c[j] += unit_cost_extra.get((s, t), 0.0)

    rows, cols, vals, sense, rhs = [], [], [], [], []  # type: ignore[var-annotated]

    fam_rows = []

    def add_row(entries, sn, rh, fam="unlabelled"):
        fam_rows.append(fam)
        r = len(rhs)
        for j, v in entries:
            rows.append(r); cols.append(j); vals.append(v)
        sense.append(sn); rhs.append(rh)

    # capacity per (line, day), net of the changeover allowance;
    # cap_override[(line, day)] replaces the RHS (0.0 = line down)
    cap_override = cap_override or {}
    for l in lines:
        for t in range(days):
            ent = [(xidx[(s, t, l)], 1.0 / sku[s][0])
                   for s in planned if (s, t, l) in xidx]
            if ent:
                add_row(ent, "L", cap_override.get((l, t), cap_eff_l.get(l, cap_eff)),
                        "line-day capacity")
    # linking: sum_l x_itl <= M_it * y_it, tight M (intermediates: the
    # requirement proxy from the BOM explosion stands in for demand)
    for s in planned:
        M = linking_m(sku[s], cap_eff,
                      sum(dem[s]) if s in active_set
                      else req_bom.get(s, 0.0),
                      line_cap=cap_eff_l or None)
        for t in range(days):
            ent = [(xidx[(s, t, l)], 1.0) for l in sku[s][1]]
            ent.append((yidx[(s, t)], -M))
            add_row(ent, "L", 0.0, "setup linking (includes line capacity)")
    # P1-2 (spec p1-specs-2026-12-08.md, env BRAIN_DISAGG_LINKING=1, default
    # off = bit-identical): disaggregated per-line setup linking
    # x[s,t,l] <= U[s,l] * y[s,t], U[s,l] = min(line-day capacity of l in
    # units of s, total requirement of s + 1). Valid for every
    # integer-feasible point (implied by the line-day capacity rows and
    # the aggregate linking row); it only cuts fractional LP points. No
    # new binaries. Rows are added only where U < M (otherwise the
    # aggregate row dominates). Refused with linking-M v3, whose w <= y
    # rows already disaggregate the linking, so the two never stack
    # silently.
    import os
    if os.environ.get("BRAIN_DISAGG_LINKING", "0") == "1":
        if v3:
            raise ValueError("BRAIN_DISAGG_LINKING=1 with BRAIN_LINKING_M=v3: "
                             "v3 already disaggregates setup linking via "
                             "w <= y; use one or the other")
        for s in planned:
            M = linking_m(sku[s], cap_eff,
                          sum(dem[s]) if s in active_set
                          else req_bom.get(s, 0.0),
                          line_cap=cap_eff_l or None)
            req_dl = (sum(dem[s]) if s in active_set
                      else req_bom.get(s, 0.0))
            for l in sku[s][1]:
                U = min(cap_eff_l.get(l, cap_eff) * sku[s][0], req_dl + 1.0)
                if U < M - 1e-9:
                    for t in range(days):
                        if (s, t, l) in xidx:
                            add_row([(xidx[(s, t, l)], 1.0),
                                     (yidx[(s, t)], -U)], "L", 0.0,
                                    "disaggregated per-line setup linking")
    if v3:
        for s in active:
            for u in range(days):
                if dem3[s][u] > 0:
                    ent = [(widx[(s, tau, u)], 1.0) for tau in range(days)]
                    ent.append((wun[(s, u)], 1.0))
                    add_row(ent, "E", 1.0, "v3 demand assignment")
            for tau in range(days):
                # w <= y (disaggregated setup linking, the strength of v3)
                for u in range(days):
                    if (s, tau, u) in widx:
                        add_row([(widx[(s, tau, u)], 1.0),
                                 (yidx[(s, tau)], -1.0)], "L", 0.0,
                                "v3 w <= y")
                ent = [(xidx[(s, tau, l)], 1.0) for l in sku[s][1]]
                ent += [(widx[(s, tau, u)], -dem3[s][u])
                        for u in range(days) if (s, tau, u) in widx]
                add_row(ent, "E", 0.0, "v3 production = assigned demand")
    # hard shared-resource limits (allocate-then-solve shares):
    # mat_cap[(material, day)] caps material consumed by that day's
    # production; lab_cap[day] caps line-minutes used that day
    if mat_cap or lab_cap:
        recipes = _recipe_data(factory)
        for (r, t), capv in (mat_cap or {}).items():
            ent = [(xidx[(s, t, l)], recipes.get(s, {}).get(r, 0.0))
                   for s in planned for l in sku[s][1]
                   if (s, t, l) in xidx
                   and recipes.get(s, {}).get(r, 0.0)]
            if ent:
                add_row(ent, "L", capv, "shared material cap")
        for t, capv in (lab_cap or {}).items():
            ent = [(xidx[(s, t, l)], 1.0 / sku[s][0])
                   for s in planned for l in sku[s][1]
                   if (s, t, l) in xidx]
            if ent:
                add_row(ent, "L", capv, "shared labour cap")
    # coverage with lateness / earliness (cumulative, per SKU-day)
    for s in (active if not v3 else []):
        cum = 0.0
        for t in range(days):
            cum += dem[s][t]
            target = cum - inv0.get(s, 0.0)
            ent = [(xidx[(s, tau, l)], 1.0)
                   for tau in range(t + 1) for l in sku[s][1]]
            ent.append((loidx[(s, t)], 1.0))
            add_row(ent, "G", target, "demand coverage (late var)")
            ent_e = [(xidx[(s, tau, l)], 1.0)
                     for tau in range(t + 1) for l in sku[s][1]]
            ent_e.append((eidx[(s, t)], -1.0))
            add_row(ent_e, "L", target, "earliness")
            if (s, t) in sidx:
                ent_s = [(xidx[(s, tau, l)], 1.0)
                         for tau in range(t + 1) for l in sku[s][1]]
                ent_s.append((sidx[(s, t)], 1.0))
                add_row(ent_s, "G", target + ss_min[s],
                        "safety-stock shortfall")

    # P1-1 (spec p1-specs-2026-12-08.md, env BRAIN_INV_STATE=1, default off
    # = bit-identical): inventory-state reformulation + (l,S)-style cover
    # rows. The earliness slack e[s,t] IS the closing stock and the
    # lateness slack lo[s,t] the cumulative shortfall; the reformulation
    # ties them with per-day balance rows
    #   sum_l x[s,t,l] + e[s,t-1] - lo[s,t-1] + lo[s,t] - e[s,t] = dem[s,t]
    # (t=0: inv0[s] stands in for e[s,-1]). Exact re-expression: every
    # original optimum has a tight-slack representative satisfying the
    # balance (both slacks cost > 0; a slack-inflated optimum is never
    # unique in x), and every solution of the tightened model is feasible
    # in the original. Cover rows (valid at every integer-feasible point):
    #   sum_l x[s,t,l] - R_t * y[s,t] - lo[s,t-1] <= 0,  t >= 1
    # with R_t = remaining demand from day t to the window end
    # (T_end - T_{t-1}, T the cumulative demand net of inv0): production
    # on day t serves (a) shortfall outstanding at t-1, at most
    # lo[s,t-1] since coverage forces lo >= true shortfall, and (b)
    # demand due day t or later, at most R_t. In fractional solutions
    # without shortfall this caps late-day production by the remaining
    # demand per setup instead of the full-horizon M. Rows are added only
    # where R_t < M (else the aggregate linking row dominates). Static
    # rows, not solver-callback cuts: the HiGHS wrapper builds the model
    # once and has no lazy-constraint surface; the family is small (one
    # per SKU-day). Refused with linking-M v3 (no lo/e variables exist
    # there; v3 is itself the extended reformulation).
    import os
    if os.environ.get("BRAIN_INV_STATE", "0") == "1":
        if v3:
            raise ValueError("BRAIN_INV_STATE=1 with BRAIN_LINKING_M=v3: "
                             "v3 replaces the coverage rows; use one or "
                             "the other")
        for s in active:
            T = []
            cum = 0.0
            for u in range(days):
                cum += dem[s][u]
                T.append(cum - inv0.get(s, 0.0))
            M = linking_m(sku[s], cap_eff, sum(dem[s]),
                          line_cap=cap_eff_l or None)
            for t in range(days):
                ent = [(xidx[(s, t, l)], 1.0) for l in sku[s][1]]
                if t > 0:
                    ent.append((eidx[(s, t - 1)], 1.0))
                    ent.append((loidx[(s, t - 1)], -1.0))
                ent.append((loidx[(s, t)], 1.0))
                ent.append((eidx[(s, t)], -1.0))
                add_row(ent, "E",
                        dem[s][t] - (inv0.get(s, 0.0) if t == 0 else 0.0),
                        "P1-1 inventory balance")
            for t in range(1, days):
                R = T[days - 1] - T[t - 1]
                if 1e-9 < R < M - 1e-9:
                    ent = [(xidx[(s, t, l)], 1.0) for l in sku[s][1]]
                    ent.append((yidx[(s, t)], -R))
                    ent.append((loidx[(s, t - 1)], -1.0))
                    add_row(ent, "L", 0.0, "P1-1 (l,S) cover")
    # shelf-life stock bound (opt-in; shelf_days None = bit-identical).
    # Stock at the end of day t must be consumable within the shelf life:
    # e[s,t] >= stock(s,t) (e is minimized, so equality at the optimum
    # whenever the early weight is positive), so bounding e bounds stock.
    # Forward demand within (t, t + shelf] is the bound; demand already
    # late is served from new production (age 0), not from stock. Hard:
    # a window that cannot meet it produces backlog, never old stock.
    # inv0 is treated as age 0 (its true age is not in the records).
    if shelf_days:
        for s in active:
            shelf = shelf_days.get(s)
            if shelf is None:
                continue
            span = max(0, int(shelf))
            for t in range(days):
                fwd = sum(dem[s][u] for u in range(t + 1, min(days, t + 1 + span)))
                add_row([(eidx[(s, t)], 1.0)], "L", fwd,
                        "shelf-life stock bound")
    # F3 stage 2: per-intermediate material balance, cumulative per day:
    # production of I up to t + opening stock >= consumption of I by
    # every modelled parent up to t + bom_lead_days. Stage 3c (opt-in,
    # default 0 = bit-identical): a positive lead makes the bucket plan
    # intermediates at least that many days before their consumption,
    # so the sequencing level can serve parents from stock instead of
    # physically impossible same-day produce+consume mixes (measured
    # need: SET1 2026-12-01, 6000 units honestly unproducible without
    # it). Parents without variables (no demand chain reaching them)
    # are not modelled and consume nothing here.
    if link_bom:
        for i in inter:
            for t in range(days):
                ent = [(xidx[(i, tau, l)], 1.0)
                       for tau in range(t + 1) for l in sku[i][1]]
                thr = min(days, t + 1 + bom_lead_days)
                for p, ratio in parents.get(i, []):
                    if p not in active_set and p not in inter:
                        continue
                    ent += [(xidx[(p, tau, l)], -ratio)
                            for tau in range(thr) for l in sku[p][1]
                            if (p, tau, l) in xidx]
                add_row(ent, "G", -inv0.get(i, 0.0), "bom balance")
    lb = np.zeros(n_vars)
    ub = np.full(n_vars, np.inf)
    integ = np.zeros(n_vars)
    for j in yidx.values():
        ub[j] = 1.0
        integ[j] = 1
    if weights.enforce_maxlateness:
        # hard lateness bound: by day dd + L the cumulative coverage
        # must include every demand due <= dd (FIFO per SKU), so the
        # lateness variable at day t is at most cum(t) - required(t)
        for s_ in active:
            cum_s, run = [], 0.0
            for t_ in range(days):
                run += dem[s_][t_]
                cum_s.append(run)
            hard = []   # (deadline day, cumulative demand due by then)
            for (ms, dd, _q, _p, ml) in dem_meta:
                if ms != s_ or ml is None:
                    continue
                L = max(0, -(-int(ml.total_seconds()) // 86400))
                hard.append((dd + L, cum_s[dd]))
            for t_ in range(days):
                req = max([r for (dl, r) in hard if dl <= t_], default=None)
                if req is not None:
                    ub[loidx[(s_, t_)]] = max(0.0, cum_s[t_] - req)
    A = coo_matrix((vals, (rows, cols)), shape=(len(rhs), n_vars)).tocsr()
    mip = MIP("buckets", c, A, tuple(sense), np.array(rhs, dtype=float),
              lb, ub, integ, tuple(fam_rows))
    return mip, {"x": xidx, "y": yidx, "active": active, "sku": sku,
                 "skipped": skipped, "inter": inter}


def solve_buckets(factory: Factory, horizon_start: datetime, days: int,
                  cap_min: float, chg_allowance: float = DEFAULT_CHG_ALLOWANCE,
                  time_limit_s: float = 60.0, inv0: dict | None = None,
                  extra_due_day0: dict | None = None,
                  cap_override: dict | None = None,
                  weights: ObjectiveWeights = DEFAULT_WEIGHTS,
                  unit_cost_extra: dict | None = None,
                  mat_cap: dict | None = None,
                  lab_cap: dict | None = None,
                  shelf_days: dict | None = None,
                  link_bom: bool = False,
                  bom_lead_days: int = 0,
                  cap_min_by_line: dict | None = None
                  ) -> BucketResult:
    """Level 1 solve; objective recomputed from the assignment.

    unit_cost_extra: optional {(sku, day): per-unit penalty} - the
    Lagrangian link prices of Phase D. When given, the RETURNED
    objective INCLUDES the penalties: that penalized value is exactly
    the per-plant Lagrangian dual value, which is what the coupled
    coordinator needs. True-cost recomputation from the assignment is
    the coupled module's job, never assumed here."""
    mip, maps = build_bucket_mip(factory, horizon_start, days, cap_min,
                                 chg_allowance, inv0, extra_due_day0,
                                 cap_override, weights, unit_cost_extra,
                                 mat_cap=mat_cap, lab_cap=lab_cap,
                                 shelf_days=shelf_days, link_bom=link_bom,
                                 bom_lead_days=bom_lead_days,
                                 cap_min_by_line=cap_min_by_line)
    if not maps["active"]:
        return BucketResult("no-demand", 0.0, 0.0, {}, maps["skipped"], 0, 0)
    res = solve_mip(mip, time_limit_s=time_limit_s, mip_rel_gap=0.0,
                    node_limit=BUCKET_NODE_LIMIT)
    n_bin = int(mip.integrality.sum())
    n_rows = int(mip.A.shape[0])
    if res["x"] is None:
        return BucketResult(str(res["status"]), None, None, {},
                            maps["skipped"], n_bin, len(mip.c), n_rows)
    x = res["x"]
    qty = {k: float(x[j]) for k, j in maps["x"].items() if x[j] > 1e-6}
    return BucketResult(str(res["status"]), res["objective"],
                        res.get("gap"), qty, maps["skipped"], n_bin,
                        len(mip.c), n_rows,
                        status_consistency=res.get("status_consistency"))


def solve_day_sequences(factory: Factory, bucket: BucketResult,
                        cap_min: float, window_start_day: int = 0,
                        time_limit_s: float = 10.0
                        ) -> tuple[list[LotAssignment], list[str]]:
    """Level 2: exact per line-day sequencing with the setup matrix.

    One CP-SAT circuit per line-day over its assigned lots plus a dummy
    start node; minimize total changeover subject to the line-day
    capacity. Emits absolute day indexes (window_start_day + t).
    """
    from ortools.sat.python import cp_model

    sku = _sku_data(factory)
    matrices = {m.name: m for m in factory.setup_matrices}
    res_mtx = {r.name: matrices.get(r.setup_matrix)  # type: ignore[arg-type]
               for r in factory.resources}
    by_ld: dict[tuple[str, int], list[tuple[str, float]]] = {}
    for (s, t, l), q in bucket.qty.items():
        by_ld.setdefault((l, t), []).append((s, q))
    assignments: list[LotAssignment] = []
    problems: list[str] = []
    for (l, t) in sorted(by_ld):
        lots = sorted(by_ld[(l, t)])
        mtx = res_mtx.get(l)
        if mtx is None:
            problems.append(f"{l} day {t}: no setup matrix")
            continue
        prod = [math.ceil(q / sku[s.split("#")[0]][0] - 1e-9)
                for s, q in lots]
        states = [sku[s.split("#")[0]][2] for s, q in lots]
        n = len(lots)
        budget = int(cap_min) - sum(prod)
        if budget < 0:
            problems.append(f"{l} day {t}: production {sum(prod)} min "
                            f"alone exceeds capacity {cap_min}")
            continue
        m = cp_model.CpModel()
        arcs, arc_cost = [], []
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                lit = m.new_bool_var(f"a{i}_{j}")
                arcs.append((i, j, lit))
                d = mtx.duration_between(states[i], states[j])
                if d is None:
                    problems.append(f"{l} day {t}: no changeover rule "
                                    f"{states[i]} -> {states[j]}")
                    continue
                arc_cost.append((lit, int(d.total_seconds() // 60)))
        for i in range(n):
            lit = m.new_bool_var(f"start_{i}")
            arcs.append((n, i, lit)); arc_cost.append((lit, 0))
            lit = m.new_bool_var(f"end_{i}")
            arcs.append((i, n, lit)); arc_cost.append((lit, 0))
        m.add_circuit(arcs)
        total_chg = sum(lit * cst for lit, cst in arc_cost)
        m.add(total_chg <= budget)
        m.minimize(total_chg)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_s
        status = solver.solve(m)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            problems.append(f"{l} day {t}: sequencing infeasible "
                            f"({solver.status_name(status)}); changeover "
                            "allowance too tight for this mix")
            continue
        succ = {i: j for (i, j, lit) in arcs if solver.value(lit)}
        order, node = [], n
        for _ in range(n):
            node = succ[node]
            order.append(node)
        prev = None
        for pos, i in enumerate(order):
            chg = 0.0 if prev is None else matrices_duration(mtx, prev,
                                                             states[i])
            assignments.append(LotAssignment(l, window_start_day + t,
                                             lots[i][0].split("#")[0],
                                             lots[i][1], pos, chg))
            prev = states[i]
    return assignments, problems


def matrices_duration(mtx, a: str, b: str) -> float:
    d = mtx.duration_between(a, b)
    return math.inf if d is None else d.total_seconds() / 60.0


def chunk_lots(sku: dict, qty: dict, cap_min: float,
               cap_min_by_line: dict | None = None
               ) -> dict[int, list[tuple[str, float]]]:
    """(sku, day) quantities -> per-day chunked lots named 'SKU#k'.

    Chunks never exceed half a line-day of production so any two share
    a line; chunks of one SKU share its setup state, so sequencing
    places them adjacently at zero changeover when useful. With
    cap_min_by_line (F6) the chunk bound uses the SMALLEST eligible
    line's capacity, so a chunk still fits wherever it lands.
    """
    day_lots: dict[int, list[tuple[str, float]]] = {}
    for (s, t), q in sorted(qty.items()):
        rate = sku[s][0]
        cap_s = min((cap_min_by_line or {}).get(l, cap_min)
                    for l in sku[s][1])
        max_chunk = math.floor(0.5 * cap_s * rate)
        n_chunks = max(1, math.ceil(q / max_chunk))
        for k in range(n_chunks):
            lo = k * max_chunk
            chunk = min(q, lo + max_chunk) - lo
            if chunk > 1e-6:
                day_lots.setdefault(t, []).append((f"{s}#{k}", chunk))
    return day_lots



def _identical_line_groups(lines: list[str],
                           chunks: list[tuple[str, float]],
                           sku: dict, res_mtx: dict
                           ) -> list[list[str]]:
    """Groups of lines that are interchangeable for this day's model:
    same eligible-SKU set over the day's SKUs and same setup matrix.
    Only groups of size >= 2 are returned (nothing to order in a
    singleton). Williams ch.6 symmetry."""
    day_skus = sorted({name.split("#")[0] for name, _ in chunks})
    groups: dict[tuple, list[str]] = {}
    for l in lines:
        elig = frozenset(snm for snm in day_skus if l in sku[snm][1])
        mtx = res_mtx.get(l)
        groups.setdefault((elig, getattr(mtx, "name", None)),
                          []).append(l)
    return [sorted(g) for g in groups.values() if len(g) >= 2]

def _bom_consumption(factory: Factory) -> dict:
    """{parent sku: {consumed item: ratio}} from operations (positive
    material = produced, negative = consumed)."""
    recipes: dict = {}
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        consumed = {m.item: -m.quantity for m in op.materials
                    if m.quantity < 0}
        if produced and consumed:
            recipes.setdefault(produced[0], {}).update(consumed)
    return recipes


def _build_day_model(factory: Factory, chunks: list[tuple[str, float]],
                     day: int, cap_min: float,
                     sku: dict, prod: dict, state: dict,
                     hint: dict | None,
                     fixed: dict | None,
                     blacklist: frozenset,
                     weights: "ObjectiveWeights | None",
                     link_bom: bool = False,
                     bom_timing: dict | None = None,
                     cap_min_by_line: dict | None = None):
    """Build the integrated day CP-SAT model. Returns (info, problems):
    info is None when the model cannot be built (problems explains).

    F3 stage 3b (opt-in, default off = bit-identical model): when
    link_bom is set and bom_timing names same-day quantities of
    intermediates that consumption depends on (computed by
    solve_window's stock walk), add per-state-group start-time
    variables propagated over each line's state tour (t_j = t_i +
    production_i + changeover_ij on active arcs, 0 on the start arc),
    a start-time variable per chunk (state-group time plus the
    within-group sorted offset), and FIFO-matched precedence rows:
    each consuming lot starts no earlier than the point in the
    matched producer lot's run where its cumulative same-day need has
    been produced (partial flow - units become available during the
    run, not only at its end; an earlier whole-lot version forced
    waits for the full producer run and made SET1 days with large
    intermediate lots infeasible - measured, set1-map 2026-12-01).
    FIFO matching is a restriction (another feasible flow might order
    differently), but never an unsound one. Stock already covering
    consumption is offset first (covered quantity needs no same-day
    order). With link_bom False or no same-day need, no variable or
    constraint is added and the model is bit-identical to the
    default."""
    from ortools.sat.python import cp_model

    matrices = {m.name: m for m in factory.setup_matrices}
    res_mtx = {r.name: matrices.get(r.setup_matrix)  # type: ignore[arg-type]
               for r in factory.resources}
    m = cp_model.CpModel()
    x = {}
    for name, _ in chunks:
        for l in sku[name.split("#")[0]][1]:
            if l not in blacklist:
                x[(name, l)] = m.new_bool_var(f"x_{name}_{l}")
    for name, _ in chunks:
        eligible = [x[(name, l)] for l in sku[name.split("#")[0]][1]
                    if (name, l) in x]
        if not eligible:
            return None, [f"day {day}: {name} has no eligible line"]
        m.add_exactly_one(eligible)
    if hint:
        for (name, l), var in x.items():
            m.add_hint(var, 1 if hint.get(name) == l else 0)
    if fixed:
        for name, l in fixed.items():
            if (name, l) in x:
                m.add(x[(name, l)] == 1)
            else:
                return None, [f"day {day}: fixed chunk {name} cannot "
                              f"run on {l}"]
    lines = sorted({l for name, _ in chunks
                    for l in sku[name.split("#")[0]][1]})
    # Symmetry breaking (Williams ch.6; patterns.symmetry_break_order):
    # lines that are interchangeable FOR THIS DAY (same eligible SKU
    # set, same setup matrix; efficiency is a bucket-level concept,
    # rates are SKU-level here) produce permuted duplicate optima, so
    # order their production loads. Sound: any solution has a line-
    # permuted twin with non-increasing loads and identical cost.
    # Lines pinned by `fixed` are excluded - a pinned chunk ties a
    # chunk to a NAMED line, so no permutation of it is valid.
    pinned = set(fixed.values()) if fixed else set()
    for group in _identical_line_groups(lines, chunks, sku, res_mtx):
        free = [l for l in group if l not in pinned]
        for l1, l2 in zip(free, free[1:]):
            load1 = sum(prod[c] * x[(c, l1)] for c, _ in chunks
                        if (c, l1) in x)
            load2 = sum(prod[c] * x[(c, l2)] for c, _ in chunks
                        if (c, l2) in x)
            m.add(load1 >= load2)
    state_chunks: dict[tuple[str, str], list[str]] = {}
    for l in lines:
        for name, _ in chunks:
            if (name, l) in x:
                state_chunks.setdefault((l, state[name]), []).append(name)
    line_data: dict[str, tuple] = {}
    total_cost_terms: list[tuple] = []
    for l in lines:
        mtx = res_mtx.get(l)
        if mtx is None:
            return None, [f"{l}: no setup matrix"]
        states = sorted(s for (ll, s) in state_chunks if ll == l)
        if not states:
            continue
        p_st = {s: m.new_bool_var(f"p_{l}_{s}") for s in states}
        for s in states:
            members = state_chunks[(l, s)]
            for name in members:
                m.add(x[(name, l)] <= p_st[s])
            m.add(sum(x[(name, l)] for name in members) >= p_st[s])
        n = len(states)
        D = n
        arcs, arc_costs = [], []
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                d = mtx.duration_between(states[i], states[j])
                if d is None:
                    return None, [f"{l} day {day}: no changeover rule "
                                  f"{states[i]} -> {states[j]}"]
                lit = m.new_bool_var(f"t_{l}_{i}_{j}")
                arcs.append((i, j, lit))
                arc_costs.append((lit, int(d.total_seconds() // 60)))
                m.add(lit <= p_st[states[i]])
                m.add(lit <= p_st[states[j]])
            st = m.new_bool_var(f"st_{l}_{i}")
            arcs.append((D, i, st)); arc_costs.append((st, 0))
            m.add(st <= p_st[states[i]])
            en = m.new_bool_var(f"en_{l}_{i}")
            arcs.append((i, D, en)); arc_costs.append((en, 0))
            m.add(en <= p_st[states[i]])
        for i in range(n):
            sl = m.new_bool_var(f"sl_{l}_{i}")
            arcs.append((i, i, sl)); arc_costs.append((sl, 0))
            m.add(sl == 1 - p_st[states[i]])
        dsl = m.new_bool_var(f"dsl_{l}")
        arcs.append((D, D, dsl)); arc_costs.append((dsl, 0))
        for i in range(n):
            m.add(dsl <= 1 - p_st[states[i]])
        m.add_circuit(arcs)
        members_all = [name for s in states for name in state_chunks[(l, s)]]
        load = (sum(prod[c] * x[(c, l)] for c in members_all)
                + sum(lit * cst for lit, cst in arc_costs))
        cap_l = int((cap_min_by_line or {}).get(l, cap_min))
        m.add(load <= cap_l)  # type: ignore[operator]  # reason: ortools linear expr <= int is not typed
        line_data[l] = (states, D, arcs)
        total_cost_terms.extend(arc_costs)
    if weights is not None and weights.energy:
        # energy slider: per-chunk-line production cost, x1000 for int
        eff = {r.name: r.efficiency for r in factory.resources}
        for (name, l), var in x.items():
            per_min = weights.energy * (2.0 - eff.get(l, 1.0))
            total_cost_terms.append(
                (var, int(round(per_min * prod[name] * 1000))))
    start_vars: dict | None = None
    if link_bom and bom_timing and any(v > 1e-9
                                       for v in bom_timing.values()):
        recipes = _bom_consumption(factory)
        t_group: dict = {}
        for l, (states, D, arcs) in line_data.items():
            mtx = res_mtx[l]
            if mtx is None:
                continue  # unreachable: the line loop already rejected
            cap_l = int((cap_min_by_line or {}).get(l, cap_min))
            for s in states:
                t_group[(l, s)] = m.new_int_var(0, cap_l,
                                                f"tb_{l}_{s}")
            prod_g = {s: sum(prod[c] * x[(c, l)]
                             for c in state_chunks[(l, s)])
                      for s in states}
            for (a, b, lit) in arcs:
                if a != D and b != D and a != b:
                    # lower bounds, not equalities: a line may idle
                    # (e.g. a parent lot waiting on another line's
                    # intermediate), so times are earliest-start bounds
                    # propagated over the tour. The first group is
                    # bounded only by its var's 0 lower bound.
                    d = mtx.duration_between(states[a], states[b])
                    if d is None:
                        continue  # unreachable: checked in the line loop
                    cost = int(d.total_seconds() // 60)
                    m.add(t_group[(l, states[b])]
                          >= t_group[(l, states[a])]
                          + prod_g[states[a]] + cost
                          ).only_enforce_if(lit)
            for s in states:
                # every group, including the tour's last, finishes
                # inside the day even when it idled first
                m.add(t_group[(l, s)] + prod_g[s] <= cap_l)
        start_vars = {}
        for name, _ in chunks:
            # the bound must cover whichever eligible line the chunk
            # lands on (caps may differ per line, F6)
            cap_hi = int(max([cap_min]
                             + [cap_min_by_line.get(l, cap_min)
                                for l in sku[name.split("#")[0]][1]]
                             if cap_min_by_line else [cap_min]))
            sv = m.new_int_var(0, cap_hi, f"ts_{name}")
            for l in sku[name.split("#")[0]][1]:
                if (name, l) not in x:
                    continue
                s = state[name]
                members = sorted(state_chunks[(l, s)])
                off = sum(prod[members[k]] * x[(members[k], l)]
                          for k in range(members.index(name)))
                m.add(sv == t_group[(l, s)] + off
                      ).only_enforce_if(x[(name, l)])
            start_vars[name] = sv
        for item, need in sorted(bom_timing.items()):
            if need <= 1e-9:
                continue
            prods = sorted((name, q) for name, q in chunks
                           if name.split("#")[0] == item)
            cons = sorted((name, q * recipes[s][item])
                          for name, q in chunks
                          for s in [name.split("#")[0]]
                          if item in recipes.get(s, {}))
            if not prods or not cons:
                # no same-day producer (or consumer): nothing to
                # order; a shortfall is the validator's balance finding
                continue
            covered = max(0.0, sum(q for _, q in cons) - need)
            cum_p = 0.0
            pi = 0
            cum_c = 0.0
            for cname, cq in cons:
                cum_c += cq
                target = cum_c - covered
                if target <= 1e-9:
                    continue
                while (pi < len(prods)
                       and cum_p + prods[pi][1] < target - 1e-9):
                    cum_p += prods[pi][1]
                    pi += 1
                if pi >= len(prods):
                    break  # production short: validator reports balance
                pname, pqty = prods[pi]
                # Partial flow: units become available DURING the
                # producer's run, so the consumer waits only for the
                # fraction of the run covering its cumulative
                # same-day need, not for the whole producer lot.
                frac = min(1.0, (target - cum_p) / pqty)
                wait = math.ceil(prod[pname] * frac - 1e-9)
                m.add(start_vars[cname] >= start_vars[pname] + wait)
    m.minimize(sum(lit * cst for lit, cst in total_cost_terms))
    return ({"m": m, "x": x, "state_chunks": state_chunks,
             "line_data": line_data, "res_mtx": res_mtx,
             "start_vars": start_vars},
            [])


def solve_day_exact(factory: Factory, chunks: list[tuple[str, float]],
                    day: int, cap_min: float, window_start_day: int = 0,
                    time_limit_s: float = 60.0,
                    hint: dict | None = None,
                    fixed: dict | None = None,
                    line_blacklist: frozenset | None = None,
                    weights: "ObjectiveWeights | None" = None,
                    num_workers: int | None = None,
                    unknown_attempts: int = 3,
                    notes: list | None = None,
                    max_limit_s: float = 120.0,
                    det_limit: bool = False,
                    pin_fractions: tuple = (0.25,),
                    link_bom: bool = False,
                    bom_timing: dict | None = None,
                    cap_min_by_line: dict | None = None
                    ) -> tuple[list[LotAssignment], list[str]]:
    """One day, one integrated CP-SAT model, exact at the true cost level.

    Lots of the same setup state are interchangeable for changeover
    purposes (same state -> zero changeover), so the model decides:
    (i) which eligible line each chunk runs on (exactly one),
    (ii) per line, a circuit over the distinct STATES present on it.
    The exact lot-level cost follows: concatenate each state group's
    chunks; changeovers happen only between state groups, priced by the
    setup matrix. Capacity per line-day: production + exact state-tour
    changeovers <= cap_min. No allowances, no reserves at this level.
    A hint (chunk -> line, e.g. from the bucket level) seeds the search
    but never constrains it (CP-SAT Primer, Coding Patterns).

    cap_min_by_line (F6, opt-in, default None = bit-identical):
    per-line daily capacity in minutes; lines missing from the dict
    keep cap_min.

    link_bom / bom_timing (F3 stage 3b, opt-in, default off =
    bit-identical model): enforce intermediate-before-parent order at
    the minute level via start-time variables over the state tour; see
    _build_day_model. When enforcement is active every returned lot
    carries its start minute in LotAssignment.start_min (else -1), so
    the independent validator can measure the order instead of
    assuming it.
    """
    from ortools.sat.python import cp_model

    # Chunk names key the model's variables; repeated names (accepted
    # input for interchangeable same-SKU lots, and what a repair move
    # produces when the target day already has the same name) would
    # merge into one variable and silently drop the other's quantity
    # (measured on SET3 2026-12-01). Normalize to unique names so
    # every lot keeps its quantity; hints keyed by the original name
    # simply do not apply to renamed lots (hints never constrain).
    seen: set = set()
    uniq: list[tuple[str, float]] = []
    for n, q in chunks:
        nn = n
        k = 1
        while nn in seen:
            k += 1
            nn = f"{n}#d{k}"
        seen.add(nn)
        uniq.append((nn, q))
    chunks = uniq
    sku = _sku_data(factory)
    prod = {name: math.ceil(q / sku[name.split("#")[0]][0] - 1e-9)
            for name, q in chunks}
    state = {name: sku[name.split("#")[0]][2] for name, q in chunks}
    qty_of = dict(chunks)
    blacklist = line_blacklist or frozenset()
    if hint is None:
        # Automatic greedy warm start (CP-SAT Primer, Coding Patterns):
        # biggest chunks first onto the least-loaded eligible line. A
        # hint seeds the search but never constrains it. Measured need:
        # dense days (130+ chunks) with a single CP-SAT worker and no
        # incumbent seed can burn the whole budget without finding ANY
        # feasible point (plant 43 day 5: UNKNOWN after 100 s); the
        # greedy hint makes the same model decide (fabric signature
        # 3b7e07ee1b2f).
        # capacity-aware, in minutes: production + a conservative
        # changeover charge (cheapest incoming arc per extra state
        # group), preferring lines that stay under 90% of the day
        # capacity. Measured: quantity-only seeds overload lines on
        # dense days and give CP-SAT nothing repairable (plant 155
        # day 4, 138 chunks, UNKNOWN at 110 s).
        min_in_h = _min_incoming_changeover(factory)
        load: dict[str, float] = {}  # line -> minutes used
        tail_h: dict[str, str] = {}
        hint = {}
        for name, q in sorted(chunks, key=lambda cq: -cq[1]):
            elig = [l for l in sku[name.split("#")[0]][1]
                    if l not in blacklist]
            if not elig:
                continue
            st = state[name]
            def _hcost(l, name=name, st=st):
                chg = 0.0
                prev = tail_h.get(l)
                if prev is not None and prev != st:
                    chg = min_in_h.get(st, 0.0)
                e = prod[name] + chg
                cap_l = (cap_min_by_line or {}).get(l, cap_min)
                over = max(0.0, load.get(l, 0.0) + e - 0.9 * cap_l)
                return (over, load.get(l, 0.0))
            line = min(elig, key=_hcost)
            chg = 0.0
            prev = tail_h.get(line)
            if prev is not None and prev != st:
                chg = min_in_h.get(st, 0.0)
            hint[name] = line
            load[line] = load.get(line, 0.0) + prod[name] + chg
            tail_h[line] = st
    built, build_problems = _build_day_model(
        factory, chunks, day, cap_min, sku, prod, state, hint, fixed,
        blacklist, weights, link_bom=link_bom, bom_timing=bom_timing,
        cap_min_by_line=cap_min_by_line)
    if built is None:
        return [], build_problems
    m = built["m"]
    x = built["x"]
    state_chunks = built["state_chunks"]
    line_data = built["line_data"]
    res_mtx = built["res_mtx"]
    start_vars = built["start_vars"]
    solver = cp_model.CpSolver()
    if num_workers is not None:
        solver.parameters.num_workers = num_workers
    # UNKNOWN means "undecided within the limit", not "unrealizable":
    # escalate the limit (x4 per attempt, capped) before reporting.
    # INFEASIBLE is a proof and is never retried.
    limit = time_limit_s
    status = None
    for attempt in range(max(1, unknown_attempts)):
        if det_limit:
            # reproducible stop: CP-SAT deterministic time (single
            # worker, same model and hint -> same search and same
            # result); wall time is only a generous safety net
            solver.parameters.max_deterministic_time = limit
            solver.parameters.max_time_in_seconds = limit * 6.0
        else:
            solver.parameters.max_time_in_seconds = limit
        status = solver.solve(m)
        if status != cp_model.UNKNOWN or attempt == max(1, unknown_attempts) - 1:
            break
        limit = min(limit * 4.0, max_limit_s)
    if status == cp_model.UNKNOWN and fixed is None and hint:
        # Fix-and-optimize fallback (measured need: plant 155 day 4,
        # 138 chunks, single worker, still UNKNOWN at 110 s even with a
        # greedy seed - fabric signature 3b7e07ee1b2f; seeding quality
        # saturates at ~133 chunks). Pin the largest half of the chunks
        # to lines chosen by a CAPACITY-AWARE greedy (production minutes
        # + changeover estimate <= cap_min per line) and re-solve the
        # rest exactly. Two honesty guards, both measured: capacity-
        # blind pins can overload a line (first version proved
        # INFEASIBLE-under-pins), and an INFEASIBLE proof under pins
        # says NOTHING about the day itself - so a failed fallback
        # falls through to the original undecided report, never to an
        # INFEASIBLE claim. A successful fallback is not silent: the
        # restriction is reported through `notes`.
        for frac in pin_fractions:
            load: dict[str, float] = {}  # type: ignore[no-redef]
            tail_st: dict[str, str] = {}
            min_in = _min_incoming_changeover(factory)
            pinned: dict = {}
            for name, q in sorted(chunks, key=lambda cq: -cq[1]):
                if len(pinned) >= max(1, int(len(chunks) * frac)):
                    break
                st = state[name]
                best = None
                best_chg = 0.0
                for l in sku[name.split("#")[0]][1]:
                    if l in blacklist:
                        continue
                    chg = 0.0
                    prev = tail_st.get(l)
                    if prev is not None and prev != st:
                        # conservative: cheapest incoming arc to this state,
                        # not the optimistic tail->state entry (the exact
                        # tour pays at least this per extra state group)
                        chg = min_in.get(st, 0.0)
                    cap_l = (cap_min_by_line or {}).get(l, cap_min)
                    if load.get(l, 0.0) + prod[name] + chg <= 0.9 * cap_l:
                        if best is None or load.get(l, 0.0) < load.get(best, 0.0):
                            best, best_chg = l, chg
                if best is None:
                    break  # first chunk that fits nowhere: stop pinning
                pinned[name] = best  # type: ignore[index]
                load[best] = load.get(best, 0.0) + prod[name] + best_chg
                tail_st[best] = st
            if pinned:
                asg, probs = solve_day_exact(
                    factory, chunks, day, cap_min, window_start_day,
                    min(max(60.0, time_limit_s), max_limit_s), hint=hint,
                    fixed=pinned,  # type: ignore[arg-type]
                    line_blacklist=line_blacklist, weights=weights,
                    num_workers=num_workers, unknown_attempts=1, det_limit=det_limit,
                    notes=notes, link_bom=link_bom, bom_timing=bom_timing,
                    cap_min_by_line=cap_min_by_line)
                if asg:
                    if notes is not None:
                        notes.append(
                            f"day {day}: decided with fixed-prefix "
                            f"restriction (largest {len(pinned)} of "
                            f"{len(chunks)} chunks pinned to capacity-aware "
                            "greedy lines)")
                    return asg, probs
                # fallback failed: pins were our choice, so the day stays
                # undecided - fall through to the honest UNKNOWN report
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        name = solver.status_name(status)
        if name == "INFEASIBLE":
            return [], [f"day {day}: exact assignment+sequencing "
                        "INFEASIBLE; the bucket level's day mix cannot "
                        "be realized with true changeovers"]
        return [], [f"day {day}: exact assignment+sequencing {name} "
                    f"after {limit:.0f}s; undecided, not disproven - "
                    "retry with a larger sequencing time limit"]
    assignments: list[LotAssignment] = []
    for l, (states, D, arcs) in line_data.items():
        present = [i for i in range(len(states))
                   if solver.value(next(lit for (a, b, lit) in arcs
                                        if a == i and b == i)) == 0]
        if not present:
            continue
        succ = {i: j for (i, j, lit) in arcs
                if i != j and solver.value(lit)}
        order, node = [], D
        while True:
            node = succ.get(node, D)
            if node == D:
                break
            order.append(node)
        pos = 0
        prev = None
        for i in order:
            s_i = states[i]
            members = sorted(c for c in state_chunks[(l, s_i)]
                             if solver.value(x[(c, l)]))
            for k, name in enumerate(members):
                if prev is None or k > 0:
                    chg = 0.0  # line start, or same state as previous lot
                else:
                    chg = matrices_duration(res_mtx[l], prev, s_i)
                assignments.append(LotAssignment(
                    l, window_start_day + day, name.split("#")[0],
                    qty_of[name], pos, chg,
                    float(solver.value(start_vars[name]))
                    if start_vars else -1.0))
                pos += 1
                prev = s_i
    return assignments, []

def solve_window(factory: Factory, horizon_start: datetime, days: int,
                 cap_min: float, chg_allowance: float = DEFAULT_CHG_ALLOWANCE,
                 bucket_time_s: float = 60.0, seq_time_s: float = 10.0,
                 inv0: dict | None = None,
                 extra_due_day0: dict | None = None,
                 window_start_day: int = 0,
                 cap_override: dict | None = None,
                 weights: ObjectiveWeights = DEFAULT_WEIGHTS,
                 seq_num_workers: int | None = None,
                 link_bom: bool = False,
                 bom_lead_days: int = 0,
                 cap_min_by_line: dict | None = None
                 ) -> WindowPlan:
    """One window: buckets -> sequencing -> independent validation.

    link_bom (F3 stage 3, opt-in, default False = unchanged): the
    bucket level plans intermediates (stage 2), the sequencing level
    enforces intermediate-before-parent order at the minute level
    (stage 3b, see _build_day_model), and the validator measures the
    resulting start times (stage 3a findings become measured checks
    when lots carry start_min). bom_lead_days (stage 3c, opt-in,
    default 0 = unchanged) makes the bucket plan intermediates ahead
    of consumption; requires link_bom. cap_min_by_line (F6, opt-in,
    default None = unchanged): per-line daily capacity in minutes at
    every level (bucket, chunking, exact day, validator); lines
    missing from the dict keep cap_min, unknown names are rejected.
    Per-line RATES are not modelled (no measured need); rates stay
    SKU-level.
    """
    bucket = solve_buckets(factory, horizon_start, days, cap_min,
                           chg_allowance, bucket_time_s, inv0,
                           extra_due_day0, cap_override, weights,
                           link_bom=link_bom, bom_lead_days=bom_lead_days,
                           cap_min_by_line=cap_min_by_line)
    if bucket.objective is None:
        return WindowPlan(horizon_start, days, [], bucket,
                          f"bucket-level failed: {bucket.status}",
                          problems=[f"bucket level: {bucket.status}"])
    # collapse line-split quantities to (sku, day), chunk, solve each
    # day exactly (assignment + sequencing in one model)
    qty: dict[tuple[str, int], float] = {}
    for (s, t, l), q in bucket.qty.items():
        qty[(s, t)] = qty.get((s, t), 0.0) + q
    sku = _sku_data(factory)
    day_lots = chunk_lots(sku, qty, cap_min, cap_min_by_line)
    # bucket line split as per-chunk hints: chunk -> its SKU's largest
    # bucket line that day
    day_hint: dict[int, dict[str, str]] = {}
    for (s, t, l), q in bucket.qty.items():
        day_hint.setdefault(t, {}).get(f"{s}")
        best_line, best_q = None, -1.0
        for (s2, t2, l2), q2 in bucket.qty.items():
            if s2 == s and t2 == t and q2 > best_q:
                best_line, best_q = l2, q2
        day_lot_names = [n for n, _ in day_lots.get(t, [])
                         if n.split("#")[0] == s]
        for n in day_lot_names:
            day_hint[t][n] = best_line  # type: ignore[assignment]
    assignments: list[LotAssignment] = []
    problems: list[str] = []
    repair_moves: list[str] = []
    min_in = _min_incoming_changeover(factory)
    due_by_sku: dict[str, int] = {}
    for d in factory.demands:
        dd = due_day(d.due, horizon_start)
        if d.item in sku:
            due_by_sku[d.item] = max(due_by_sku.get(d.item, -1), dd)
    pending: dict[int, list[tuple[str, float]]] = {t: list(lots)
                                                   for t, lots in
                                                   day_lots.items()}
    day_notes: list[str] = []
    # stage 3b: day-by-day intermediate stock walk over the ACTUAL
    # lots queued for each day (repair moves included), so the day
    # model gets the same-day quantity that must be produced before
    # consumption. Days are solved in order and repair only pushes
    # lots forward, so pending[t] is final when day t is solved. The
    # walk uses planned chunk quantities; if a day fails, later walks
    # are approximate and the validator's measured check is the
    # verdict.
    bom_recipes = _bom_consumption(factory) if link_bom else {}
    bom_stock: dict[str, float] = {}
    if link_bom:
        for i in {it for r in bom_recipes.values() for it in r}:
            if i in sku:
                bom_stock[i] = (inv0 or {}).get(i, 0.0)
    for t in range(days):
        lots = pending.pop(t, [])
        if not lots:
            continue
        day_bom_timing: dict = {}
        if link_bom:
            consum_b: dict[str, float] = {}
            prod_b: dict[str, float] = {}
            for name, q in lots:
                s = name.split("#")[0]
                if s in bom_stock:
                    prod_b[s] = prod_b.get(s, 0.0) + q
                for it, ratio in bom_recipes.get(s, {}).items():
                    if it in bom_stock:
                        consum_b[it] = consum_b.get(it, 0.0) + q * ratio
            for i in bom_stock:
                need = max(0.0, consum_b.get(i, 0.0) - bom_stock[i])
                if need > 1e-9:
                    day_bom_timing[i] = need
                bom_stock[i] += prod_b.get(i, 0.0) - consum_b.get(i, 0.0)
        day_asg: list[LotAssignment] = []
        day_problems: list[str] = []
        for attempt in range(MAX_DAY_REPAIRS + 1):
            # Dense-day budget (measured: registry fc9f56ec5ce7 -
            # days above the ~130-chunk hint-saturation point can
            # stay UNKNOWN at the 120 s cap even with the full
            # 3b7e07ee1b2f heal chain; 2 of 249,179 assignments at
            # 53M vars). Dense days start at a bigger budget and a
            # higher escalation cap; normal days are untouched.
            dense = len(lots) > DENSE_DAY_CHUNKS
            vdense = len(lots) > VERY_DENSE_DAY_CHUNKS
            day_asg, day_problems = solve_day_exact(
                factory, lots, t, cap_min, window_start_day,
                max(seq_time_s, VERY_DENSE_DAY_BUDGET_S) if vdense
                else (max(seq_time_s, DENSE_DAY_BUDGET_S) if dense
                      else seq_time_s),
                hint=day_hint.get(t), weights=weights,
                num_workers=seq_num_workers, notes=day_notes,
                max_limit_s=(VERY_DENSE_DAY_MAX_S if vdense
                             else (DENSE_DAY_MAX_S if dense else 120.0)),
                det_limit=vdense,
                pin_fractions=(VERY_DENSE_PIN_FRACTIONS if vdense
                               else (0.25,)),
                link_bom=link_bom, bom_timing=day_bom_timing,
                cap_min_by_line=cap_min_by_line)
            if not day_problems:
                break
            if not any("INFEASIBLE" in p for p in day_problems):
                break  # UNKNOWN/error: not repairable by eviction
            if attempt == MAX_DAY_REPAIRS:
                break
            # evict the highest-pressure chunk among those that still
            # have due-date slack (moving them is free); only when none
            # can move without lateness, evict the highest-pressure
            # chunk outright. Pressure = unavoidable incoming changeover
            # of its state, then its production minutes.
            def _pressure(i):
                name, q = lots[i]
                s = name.split("#")[0]
                slack = due_by_sku.get(s, t) > t
                return (slack, min_in.get(sku[s][2], 0.0),
                        q / sku[s][0])
            evict_i = max(range(len(lots)), key=_pressure)
            name, q = lots.pop(evict_i)
            repair_moves.append(
                f"day {t}: {name} ({q:.0f} units) moved to day {t + 1} "
                "after infeasible day mix")
            if t + 1 < days:
                # chunk names repeat across days (each day's lots are
                # numbered from #0), so a moved chunk can collide with
                # a same-SKU chunk already queued for the target day.
                # The day model keys variables by name and would merge
                # the two silently (measured on SET3 2026-12-01: only
                # consecutive infeasible days prevented a silent unit
                # drop) - rename until unique.
                nxt = pending.setdefault(t + 1, [])
                taken = {n for n, _ in nxt}
                k = 0
                while name in taken:
                    k += 1
                    name = f"{name}#mv{k}"
                nxt.append((name, q))
            else:
                problems.append(
                    f"day {t}: {name} ({q:.0f} units) could not be "
                    "produced inside the horizon (repair moved it past "
                    "the last day)")
        assignments.extend(day_asg)
        problems.extend(day_problems)
    plan = WindowPlan(horizon_start, days, assignments, bucket,
                      "ok" if not problems else "sequencing problems",
                      problems=list(problems))
    v_problems, kpis = validate_window_plan(factory, plan, cap_min,
                                            inv0=inv0,
                                            day0=window_start_day,
                                            link_bom=link_bom,
                                            cap_min_by_line=cap_min_by_line)
    plan.problems.extend(v_problems)
    kpis["repair_moves"] = repair_moves
    if day_notes:
        # restricted days are valid assignments, not problems; they
        # belong in the measured record, not the verdict
        kpis["restricted_days"] = list(day_notes)
    plan.kpis = kpis
    bound = bucket.objective
    if bound and bound > 0 and kpis.get("proxy_cost") is not None:
        # labeled: bucket objective is a RELAXATION bound (capacity
        # allowance + setup-count proxy), not the true problem's bound
        plan.kpis["gap_vs_bucket_relaxation"] = \
            (kpis["proxy_cost"] - bound) / bound
    return plan


def _daily_walk(factory: Factory, horizon_start: datetime, days: int,
                assignments: list[LotAssignment], inv0: dict | None = None,
                day0: int = 0) -> dict:
    """Per-SKU day-by-day stock/backlog from returned assignments."""
    inv0 = inv0 or {}
    dem: dict[str, list[float]] = {}
    for d in factory.demands:
        day = due_day(d.due, horizon_start)
        if 0 <= day < days:
            dem.setdefault(d.item, [0.0] * days)[day] += d.quantity
    prod: dict[str, list[float]] = {}
    for a in assignments:
        day = a.day - day0
        if 0 <= day < days:
            prod.setdefault(a.sku, [0.0] * days)[day] += a.qty
    backlog_days = 0.0
    early_days = 0.0
    end_backlog = 0.0
    for s in sorted(set(dem) | set(prod)):
        stock = inv0.get(s, 0.0)
        for t in range(days):
            stock += prod.get(s, [0.0] * days)[t]
            stock -= dem.get(s, [0.0] * days)[t]
            if stock < 0:
                backlog_days += -stock
            else:
                early_days += stock
        end_backlog += max(0.0, -stock)
    return {"backlog_unit_days": backlog_days, "early_unit_days": early_days,
            "backlog_units_end": end_backlog}



def _bom_timing_findings(factory: Factory, plan: WindowPlan,
                         inv0: dict | None, day0: int) -> list[str]:
    """F3 stage 3a: measured BOM timing findings for a linked plan.

    For each intermediate (produced here and consumed by another
    operation): walk its stock day by day (inv0 + production -
    consumption by parent lots). Consumption beyond opening stock
    needs same-day production, and the sequencing level does not
    enforce intermediate-before-parent order (stage 3b), so report:
      same-line inversion  - a parent lot sequenced before an
          intermediate lot on the same line-day while same-day
          production is needed;
      cross-line same-day  - same-day production needed on a line
          other than the consuming parent's line (order between
          lines is never enforced);
      balance violation    - end-of-day stock below zero (must not
          happen in a linked plan; indicates a bug upstream).
    """
    sku = _sku_data(factory)
    recipes: dict = {}
    parents: dict = {}
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        consumed = {m.item: -m.quantity for m in op.materials
                    if m.quantity < 0}
        if produced and consumed:
            recipes[produced[0]] = consumed
            for item, ratio in consumed.items():
                parents.setdefault(item, []).append((produced[0], ratio))
    inv0 = inv0 or {}
    prod: dict = {}
    consum: dict = {}
    for a in plan.assignments:
        t = a.day - day0
        if not 0 <= t < plan.days:
            continue
        prod[(a.sku, t)] = prod.get((a.sku, t), 0.0) + a.qty
        for item, ratio in recipes.get(a.sku, {}).items():
            consum[(item, t)] = consum.get((item, t), 0.0) + a.qty * ratio
    by_ld: dict = {}
    for a in plan.assignments:
        by_ld.setdefault((a.line, a.day - day0), []).append(a)
    findings: list[str] = []
    for item in sorted(parents):
        if item not in sku:
            continue  # raw material: external supply, nothing to time
        stock = inv0.get(item, 0.0)
        for t in range(plan.days):
            c = consum.get((item, t), 0.0)
            p = prod.get((item, t), 0.0)
            need_same_day = max(0.0, c - stock)
            if need_same_day > 1e-9:
                lots_t = [a for a in plan.assignments
                          if a.day - day0 == t]
                if lots_t and all(a.start_min >= 0 for a in lots_t):
                    # stage 3b timed plan: MEASURE the order instead of
                    # assuming it. A consumer lot may start once
                    # producers covering its cumulative same-day need
                    # (net of the stock that covered earlier
                    # consumption) have finished.
                    prods_t = [
                        (a.start_min,
                         math.ceil(a.qty / sku[item][0] - 1e-9),
                         a.qty)
                        for a in lots_t if a.sku == item]
                    cons_t = sorted(
                        (a.start_min, a.qty * recipes[a.sku][item],
                         a.sku, a.line)
                        for a in lots_t
                        if item in recipes.get(a.sku, {}))
                    cum_c = 0.0
                    for st, cq, csku, cline in cons_t:
                        cum_c += cq
                        target = cum_c - stock
                        if target <= 1e-9:
                            continue
                        # measured availability at the consumer's
                        # start: day-start stock plus each producer
                        # lot's units completed by then (partial
                        # flow: a lot's units accrue linearly over
                        # its run)
                        avail = stock + sum(
                            q * min(1.0, max(0.0, (st - sp) / mp))
                            for sp, mp, q in prods_t if mp > 0)
                        if avail < cum_c - 1e-6:
                            findings.append(
                                f"bom timing: {item} day {t}: measured "
                                f"violation: {csku} lot on {cline} "
                                f"starts at {st:.0f} min with "
                                f"{avail:.4g} of {cum_c:.4g} units "
                                "available")
                            break
                    stock += p - c
                    if stock < -1e-6:
                        findings.append(
                            f"bom balance violated: {item} end of day "
                            f"{t}: {stock:.4g} units")
                    continue
                int_lines = {l for (l, lt), lots in by_ld.items()
                             if lt == t
                             and any(a.sku == item for a in lots)}
                for (l, lt), lots in sorted(by_ld.items()):
                    if lt != t:
                        continue
                    lots.sort(key=lambda a: a.seq_pos)
                    positions = [a.seq_pos for a in lots
                                 if a.sku == item]
                    for a in lots:
                        if item not in recipes.get(a.sku, {}):
                            continue
                        if any(pos > a.seq_pos for pos in positions):
                            findings.append(
                                f"bom timing: {item} day {t}: {a.sku} "
                                f"lot on {l} sequenced before its "
                                "intermediate lot; same-day production "
                                "is needed and order is not enforced")
                            break
                    if any(a.sku != item
                           and item in recipes.get(a.sku, {})
                           for a in lots) and int_lines - {l}:
                        findings.append(
                            f"bom timing: {item} day {t}: cross-line "
                            "same-day consumption; order between lines "
                            "is not enforced")
                        break
            stock += p - c
            if stock < -1e-6:
                findings.append(
                    f"bom balance violated: {item} end of day {t}: "
                    f"{stock:.4g} units")
    return findings


def validate_window_plan(factory: Factory, plan: WindowPlan,
                         cap_min: float, inv0: dict | None = None,
                         day0: int = 0,
                         link_bom: bool = False,
                         cap_min_by_line: dict | None = None
                         ) -> tuple[list[str], dict]:
    """Independent check from records + returned assignments only.

    Capacity per line-day with exact matrix changeovers in the returned
    sequence order; per-SKU daily stock walk for lateness/earliness;
    KPIs recomputed, never read from solver output.
    """
    from ..guards.invariants import assignment_findings, enforce
    sku = _sku_data(factory)
    matrices = {m.name: m for m in factory.setup_matrices}
    res_mtx = {r.name: matrices.get(r.setup_matrix) for r in factory.resources}  # type: ignore[arg-type]
    # runtime invariants on every returned lot (value + placement):
    # record mode lands them in problems, strict mode pauses the run
    problems: list[str] = enforce(
        assignment_findings(plan.assignments, plan.days, day0),
        "validate_window_plan")
    by_ld: dict[tuple[str, int], list[LotAssignment]] = {}
    for a in plan.assignments:
        by_ld.setdefault((a.line, a.day - day0), []).append(a)
    chg_total = 0.0
    for (l, t), lots in sorted(by_ld.items()):
        lots.sort(key=lambda a: a.seq_pos)
        mtx = res_mtx.get(l)
        total = 0.0
        prev = None
        seen_pos: set[int] = set()
        for a in lots:
            if a.seq_pos in seen_pos:
                problems.append(f"{l} day {t}: duplicate seq_pos {a.seq_pos}")
            seen_pos.add(a.seq_pos)
            if a.sku not in sku:
                problems.append(f"{l} day {t}: unknown sku {a.sku}")
                continue
            rate, lines, state = sku[a.sku]
            if l not in lines:
                problems.append(f"{l} day {t}: {a.sku} not eligible on {l}")
            total += a.qty / rate
            if prev is not None:
                if mtx is None:
                    problems.append(f"{l}: no setup matrix")
                else:
                    d = mtx.duration_between(prev, state)
                    if d is None:
                        problems.append(f"{l} day {t}: no rule "
                                        f"{prev} -> {state}")
                    else:
                        chg = d.total_seconds() / 60.0
                        total += chg
                        chg_total += chg
                        if abs(chg - a.chg_from_prev_min) > 0.5:
                            problems.append(
                                f"{l} day {t} pos {a.seq_pos}: recorded "
                                f"changeover {a.chg_from_prev_min} != {chg}")
            prev = state
        cap_l = (cap_min_by_line or {}).get(l, cap_min)
        if not (total <= cap_l + 0.05):   # NaN-safe: NaN fails too
            problems.append(f"{l} day {t}: {total:.1f} min > {cap_l}")
    if link_bom:
        problems.extend(_bom_timing_findings(factory, plan, inv0, day0))
    walk = _daily_walk(factory, plan.horizon_start, plan.days,
                       plan.assignments, inv0, day0)
    setups = len({(a.sku, a.day) for a in plan.assignments})
    proxy_cost = (SETUP_W * setups + LATE_W * walk["backlog_unit_days"]
                  + EARLY_W * walk["early_unit_days"])
    eff = {r.name: r.efficiency for r in factory.resources}
    prod_min = 0.0
    energy_proxy = 0.0
    for a in plan.assignments:
        if a.sku in sku:
            minutes = a.qty / sku[a.sku][0]
            prod_min += minutes
            energy_proxy += minutes * (2.0 - eff.get(a.line, 1.0))
    kpis = {"changeover_minutes": chg_total,
            "setups": setups,
            "assignments": len(plan.assignments),
            "proxy_cost": proxy_cost,
            "production_minutes": prod_min,
            "energy_proxy": energy_proxy,
            **walk}
    return problems, kpis


@dataclass
class RollingResult:
    horizon_start: datetime
    days: int                    # total simulated days
    assignments: list[LotAssignment]   # frozen only, absolute days
    windows: list[WindowPlan]
    problems: list[str]
    kpis: dict


def solve_rolling(factory: Factory, horizon_start: datetime,
                  window_days: int, freeze_days: int, n_windows: int,
                  cap_min: float,
                  chg_allowance: float = DEFAULT_CHG_ALLOWANCE,
                  bucket_time_s: float = 60.0,
                  seq_time_s: float = 10.0,
                  window_solver=None,
                  seq_num_workers: int | None = None) -> RollingResult:
    """Rolling-horizon driver: solve, freeze freeze_days, roll, repeat.

    Inventory/backlog netting per SKU over the frozen days carries the
    state forward; overproduction rides as inv0, shortfalls as
    backordered demand due on day 0 of the next window.

    window_solver defaults to solve_window; a decomposed solver (Stage
    4) with the same call contract slots in without changing the
    freeze/netting logic.
    """
    if not (1 <= freeze_days <= window_days):
        raise ValueError("freeze_days must be in [1, window_days]")
    inv: dict[str, float] = {}
    back: dict[str, float] = {}
    frozen: list[LotAssignment] = []
    windows: list[WindowPlan] = []
    problems: list[str] = []
    for w in range(n_windows):
        start_day = w * freeze_days
        ws = horizon_start + timedelta(days=start_day)
        solve = window_solver or solve_window
        plan = solve(factory, ws, window_days, cap_min,
                     chg_allowance, bucket_time_s, seq_time_s,
                     inv0=inv, extra_due_day0=back,
                     window_start_day=start_day,
                     seq_num_workers=seq_num_workers)
        windows.append(plan)
        problems.extend(f"window {w}: {p}" for p in plan.problems)
        if plan.bucket is None or plan.bucket.objective is None:
            problems.append(f"window {w}: bucket level failed "
                            f"({plan.bucket.status if plan.bucket else '?'})")
            break
        keep = [a for a in plan.assignments if
                start_day <= a.day < start_day + freeze_days]
        frozen.extend(keep)
        prod_f: dict[str, float] = defaultdict(float)
        for a in keep:
            prod_f[a.sku] += a.qty
        dem_f: dict[str, float] = defaultdict(float)
        for d in factory.demands:
            dd = due_day(d.due, horizon_start)
            if start_day <= dd < start_day + freeze_days:
                dem_f[d.item] += d.quantity
        for s in set(inv) | set(back) | set(prod_f) | set(dem_f):
            net = inv.get(s, 0.0) + prod_f.get(s, 0.0) \
                - dem_f.get(s, 0.0) - back.get(s, 0.0)
            inv[s] = max(0.0, net)
            back[s] = max(0.0, -net)
    total_days = n_windows * freeze_days
    full = WindowPlan(horizon_start, total_days, frozen, None, "frozen")
    v_problems, kpis = validate_window_plan(factory, full, cap_min)
    problems.extend(v_problems)
    kpis["backlog_units_end"] = sum(back.values())
    return RollingResult(horizon_start, total_days, frozen, windows,
                         problems, kpis)
