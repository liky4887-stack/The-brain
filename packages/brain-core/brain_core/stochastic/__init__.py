"""Stochastic programming: sample-average approximation (SAA)."""

from .saa import SaaError, SaaResult, solve_saa

__all__ = ["SaaError", "SaaResult", "solve_saa"]
