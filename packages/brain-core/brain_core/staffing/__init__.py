"""Staffing: shift rostering (Stage 4, slice 6) + queueing levels."""

from .erlang import (StaffingError, erlang_c, simulate_wait_probability,
                     staffing_level)
from .roster import (Employee, RosterResult, ShiftSpec, solve_roster,
                     validate_roster)

__all__ = ["Employee", "RosterResult", "ShiftSpec", "solve_roster",
           "validate_roster", "StaffingError", "erlang_c", "staffing_level",
           "simulate_wait_probability"]
