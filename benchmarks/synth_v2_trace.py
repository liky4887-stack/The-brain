"""SYNTHETIC v2 measurement: record every CP-SAT and scipy/HiGHS solve call (caller, status, objective, bound,
wall time, workers, limits). Observation only: wrappers call the original and return its result unchanged;
no parameter is read-modified. Opt-in via env SYNTH_TRACE=1 in synth_v2_digest.py."""
import sys

TRACE = []


def install():
    from ortools.sat.python import cp_model
    import scipy.optimize as so
    orig_solve = cp_model.CpSolver.solve

    def solve(self, model, *a, **k):
        fr = sys._getframe(1)
        st = orig_solve(self, model, *a, **k)
        try:
            obj = self.objective_value if model.proto.HasField("objective") or model.proto.HasField("floating_point_objective") else None
            bound = self.best_objective_bound if obj is not None else None
        except Exception:
            obj = bound = None
        TRACE.append({"solver": "CP-SAT", "caller": f"{fr.f_code.co_name}:{fr.f_lineno}", "status": self.status_name(st),
                      "objective": repr(obj), "best_bound": repr(bound), "wall_s": round(self.wall_time, 2),
                      "num_workers_param": self.parameters.num_workers, "max_time_s": self.parameters.max_time_in_seconds,
                      "max_det_time": self.parameters.max_deterministic_time,
                      "n_vars": len(model.proto.variables), "n_cons": len(model.proto.constraints)})
        return st

    cp_model.CpSolver.solve = solve
    orig_milp = so.milp

    def milp(*a, **k):
        fr = sys._getframe(1)
        res = orig_milp(*a, **k)
        TRACE.append({"solver": "HiGHS(scipy.milp)", "caller": f"{fr.f_code.co_name}:{fr.f_lineno}", "status": int(res.status),
                      "message": str(res.message), "mip_gap": repr(getattr(res, "mip_gap", None)),
                      "mip_node_count": repr(getattr(res, "mip_node_count", None)),
                      "objective": repr(getattr(res, "fun", None)), "dual_bound": repr(getattr(res, "mip_dual_bound", None)),
                      "options": {x: repr(y) for x, y in (k.get("options") or {}).items()}})
        return res

    so.milp = milp
