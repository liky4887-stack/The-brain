"""Parse the HiGHS MIP progress table (disp=True output) into a trajectory.

Only what the log prints is read: per progress line the elapsed time, the
best bound, the best solution and the printed gap. Nothing is estimated;
a line that does not parse is skipped and counted (never silently dropped
into the result). `at(traj, t)` returns the last line with time <= t, or
None when the log has no such line (not recorded)."""
from __future__ import annotations

import re

_NUM = r"[-+0-9.eE]+|inf|Inf"
# ... | BestBound BestSol Gap | Cuts InLp Confl. | LpIters Time
_LINE = re.compile(
    r"^\s*[A-Z]?\s*[\d.]+[kKmM]?\s+[\d.]+[kKmM]?\s+[\d.]+[kKmM]?\s+[\d.]+%\s+(?P<bound>" + _NUM
    + r")\s+(?P<sol>" + _NUM + r")\s+(?P<gap>[\d.]+%|Large|inf|Inf)"
    r".*?(?P<time>[\d.]+)s\s*$")


def _f(x):
    try:
        return float(x)
    except ValueError:
        return None


def parse(text: str) -> dict:
    traj, skipped = [], 0
    for ln in text.splitlines():
        if "%" not in ln or not ln.rstrip().endswith("s"):
            continue
        m = _LINE.match(ln)
        if not m:
            skipped += 1
            continue
        g = m.group("gap")
        traj.append({"t": float(m.group("time")),
                     "best_bound": _f(m.group("bound")),
                     "best_sol": _f(m.group("sol")),
                     "gap_pct": _f(g.rstrip("%")) if g.endswith("%") else None})
    return {"trajectory": traj, "unparsed_progress_like_lines": skipped}


def at(traj: list, t: float):
    best = None
    for r in traj:
        if r["t"] <= t:
            best = r
    return best
