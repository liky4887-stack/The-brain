"""Baseline formulation F (PROTOCOL.md section 4), written from the factory
records only. No product solver code is used; only record readers
(`_sku_data`, matrices) and the shared judge are imported."""
from __future__ import annotations
import math
from scipy.sparse import csc_matrix

from brain_core.rolling.two_level import (_sku_data, due_day, LotAssignment,
                                          DEFAULT_WEIGHTS)

SETUP_W, LATE_W, EARLY_W = (DEFAULT_WEIGHTS.setup, DEFAULT_WEIGHTS.late, DEFAULT_WEIGHTS.early)
ENERGY_W = DEFAULT_WEIGHTS.energy   # 0.0 in the product defaults (recorded in every row)


class Data:
    """Records read once: active SKUs (demand inside the window), rates, lines, changeovers."""
    def __init__(self, factory, horizon_start, days, cap):
        self.days, self.cap = days, float(cap)
        sku = _sku_data(factory)
        dem = {}
        for d in factory.demands:
            t = due_day(d.due, horizon_start)
            if 0 <= t < days:
                dem.setdefault(d.item, [0.0] * days)[t] += d.quantity
        self.skus = sorted(s for s in dem if s in sku)   # no demand in window: not modelled (cannot reduce cost)
        self.dem = {s: dem[s] for s in self.skus}
        self.rate = {s: sku[s][0] for s in self.skus}        # units per minute
        self.state = {s: sku[s][2] for s in self.skus}
        self.lines = [r.name for r in factory.resources]
        self.elig = {l: [s for s in self.skus if l in sku[s][1]] for l in self.lines}
        self.eff = {r.name: r.efficiency for r in factory.resources}
        mt = {m.name: m for m in factory.setup_matrices}
        self.mtx = {r.name: mt.get(r.setup_matrix) for r in factory.resources}

    def chg(self, l, a, b) -> float:
        if self.state[a] == self.state[b]:
            return 0.0
        dur = self.mtx[l].duration_between(self.state[a], self.state[b])
        if dur is None:
            raise ValueError(f"no changeover rule {self.state[a]} -> {self.state[b]} on {l}")
        return dur.total_seconds() / 60.0


# ---------------------------------------------------------------- MIP (HiGHS)
class MipBuilder:
    def __init__(self):
        self.lb, self.ub, self.cost, self.integer = [], [], [], []
        self.rows, self.rlb, self.rub = [], [], []

    def var(self, lb, ub, cost, integer=False):
        self.lb.append(lb); self.ub.append(ub); self.cost.append(cost); self.integer.append(integer)
        return len(self.lb) - 1

    def row(self, coefs: dict, lo, hi):
        self.rows.append(coefs); self.rlb.append(lo); self.rub.append(hi)

    def matrix(self):
        r, c, v = [], [], []
        for i, coefs in enumerate(self.rows):
            for j, x in coefs.items():
                r.append(i); c.append(j); v.append(x)
        return csc_matrix((v, (r, c)), shape=(len(self.rows), len(self.lb)))


def build_mip(D: Data):
    B = MipBuilder()
    inf = float("inf")
    y, q = {}, {}
    arcs, srt, end, u = {}, {}, {}, {}
    for l in D.lines:
        K = D.elig[l]; n = len(K)
        for d in range(D.days):
            for k in K:
                mq = D.cap * D.rate[k]
                y[k, l, d] = B.var(0, 1, 0.0, True)
                q[k, l, d] = B.var(0, mq, ENERGY_W * (2.0 - D.eff[l]) / D.rate[k])
                srt[k, l, d] = B.var(0, 1, 0.0, True); end[k, l, d] = B.var(0, 1, 0.0, True)
                u[k, l, d] = B.var(0, max(n - 1, 0), 0.0)
                B.row({q[k, l, d]: 1.0, y[k, l, d]: -mq}, -inf, 0.0)
                B.row({q[k, l, d]: 1.0, y[k, l, d]: -1.0}, 0.0, inf)
            for k in K:
                for j in K:
                    if k != j:
                        arcs[k, j, l, d] = B.var(0, 1, 0.0, True)
            for k in K:
                rin = {arcs[j, k, l, d]: 1.0 for j in K if j != k}; rin[srt[k, l, d]] = 1.0; rin[y[k, l, d]] = -1.0
                rout = {arcs[k, j, l, d]: 1.0 for j in K if j != k}; rout[end[k, l, d]] = 1.0; rout[y[k, l, d]] = -1.0
                B.row(rin, 0.0, 0.0); B.row(rout, 0.0, 0.0)
                for j in K:
                    if j != k:   # MTZ: u_k - u_j + n*a_kj <= n-1
                        B.row({u[k, l, d]: 1.0, u[j, l, d]: -1.0, arcs[k, j, l, d]: float(n)}, -inf, float(n - 1))
            B.row({srt[k, l, d]: 1.0 for k in K}, -inf, 1.0)
            cap = {q[k, l, d]: 1.0 / D.rate[k] for k in K}
            for (k, j, l2, d2), v in arcs.items():
                pass
            for k in K:
                for j in K:
                    if k != j:
                        c = D.chg(l, k, j)
                        if c:
                            cap[arcs[k, j, l, d]] = c
            B.row(cap, -inf, D.cap)
    z, bk, ek = {}, {}, {}
    for k in D.skus:
        cum = 0.0
        for d in range(D.days):
            z[k, d] = B.var(0, 1, SETUP_W)
            for l in D.lines:
                if k in D.elig[l]:
                    B.row({z[k, d]: 1.0, y[k, l, d]: -1.0}, 0.0, inf)
            cum += D.dem[k][d]
            bk[k, d] = B.var(0, inf, LATE_W); ek[k, d] = B.var(0, inf, EARLY_W)
            prod = {q[k, l, d2]: 1.0 for l in D.lines if k in D.elig[l] for d2 in range(d + 1)}
            B.row({**prod, bk[k, d]: 1.0}, cum, inf)                      # backlog >= cumdem - cumprod
            B.row({**prod, ek[k, d]: -1.0}, -inf, cum)                    # early   >= cumprod - cumdem
    meta = dict(y=y, q=q, arcs=arcs, srt=srt, end=end)
    return B, meta


def extract_mip(D: Data, x, meta, tol=1e-6):
    out = []
    for l in D.lines:
        for d in range(D.days):
            K = [k for k in D.elig[l] if x[meta["y"][k, l, d]] > 0.5]
            if not K:
                continue
            start = next((k for k in K if x[meta["srt"][k, l, d]] > 0.5), None)
            seq, cur = [], start
            while cur is not None and cur not in seq:
                seq.append(cur)
                cur = next((j for j in K if j != cur and x[meta["arcs"][cur, j, l, d]] > 0.5), None)
            for pos, k in enumerate(seq):
                chg = D.chg(l, seq[pos - 1], k) if pos else 0.0
                out.append(LotAssignment(l, d, k, float(x[meta["q"][k, l, d]]), pos, chg))
    return out


# ------------------------------------------------------------------ CP-SAT
MIN_SCALE = 100_000   # minutes -> integer; coefficients rounded UP (pessimistic, so a feasible model plan is feasible for the judge)

def build_cpsat(D: Data):
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    y, q = {}, {}
    arcs = {}
    capm = int(round(D.cap * MIN_SCALE))
    objective = []
    for l in D.lines:
        K = D.elig[l]
        for d in range(D.days):
            lits = []
            idx = {k: i + 1 for i, k in enumerate(K)}
            terms = []
            for k in K:
                mq = int(math.floor(D.cap * D.rate[k]))
                y[k, l, d] = m.NewBoolVar(f"y_{k}_{l}_{d}")
                q[k, l, d] = m.NewIntVar(0, mq, f"q_{k}_{l}_{d}")
                m.Add(q[k, l, d] <= mq * y[k, l, d]); m.Add(q[k, l, d] >= y[k, l, d])
                terms.append(int(math.ceil(MIN_SCALE / D.rate[k])) * q[k, l, d])
                e = int(round(1000 * ENERGY_W * (2.0 - D.eff[l]) * (1.0 / D.rate[k])))
                if e:
                    objective.append(e * q[k, l, d])
                lits.append((idx[k], idx[k], y[k, l, d].Not()))
            idle = m.NewBoolVar(f"idle_{l}_{d}")
            lits.append((0, 0, idle))
            m.Add(sum(y[k, l, d] for k in K) == 0).OnlyEnforceIf(idle)
            m.Add(sum(y[k, l, d] for k in K) >= 1).OnlyEnforceIf(idle.Not())
            for k in K:
                s = m.NewBoolVar(""); t = m.NewBoolVar("")
                lits.append((0, idx[k], s)); lits.append((idx[k], 0, t))
                for j in K:
                    if j != k:
                        a = m.NewBoolVar("")
                        arcs[k, j, l, d] = a
                        lits.append((idx[k], idx[j], a))
                        c = int(round(D.chg(l, k, j) * MIN_SCALE))
                        if c:
                            terms.append(c * a)
            m.AddCircuit(lits)
            m.Add(sum(terms) <= capm)
    for k in D.skus:
        cum = 0; prod = []
        for d in range(D.days):
            cum += int(math.ceil(D.dem[k][d] - 1e-9))
            zk = m.NewBoolVar("")
            for l in D.lines:
                if k in D.elig[l]:
                    m.Add(zk >= y[k, l, d])
                    prod.append(q[k, l, d])
            b = m.NewIntVar(0, 10**9, ""); e = m.NewIntVar(0, 10**9, "")
            m.Add(b >= cum - sum(prod)); m.Add(e >= sum(prod) - cum)
            objective += [int(round(1000 * SETUP_W)) * zk, int(round(1000 * LATE_W)) * b, int(round(1000 * EARLY_W)) * e]
    m.Minimize(sum(objective))
    return m, dict(y=y, q=q, arcs=arcs)


def extract_cpsat(D: Data, solver, meta):
    out = []
    for l in D.lines:
        for d in range(D.days):
            K = [k for k in D.elig[l] if solver.Value(meta["y"][k, l, d])]
            if not K:
                continue
            nxt = {}
            has_in = set()
            for k in K:
                for j in K:
                    if j != k and solver.Value(meta["arcs"][k, j, l, d]):
                        nxt[k] = j; has_in.add(j)
            start = next(k for k in K if k not in has_in)
            seq, cur = [], start
            while cur is not None:
                seq.append(cur); cur = nxt.get(cur)
            for pos, k in enumerate(seq):
                chg = D.chg(l, seq[pos - 1], k) if pos else 0.0
                out.append(LotAssignment(l, d, k, float(solver.Value(meta["q"][k, l, d])), pos, chg))
    return out
