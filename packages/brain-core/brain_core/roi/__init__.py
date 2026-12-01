"""Synthetic ROI calculator: arithmetic on the USER'S OWN assumptions.

Nothing here is a measurement and no number is evidence of savings. Every
output carries the label below. There are no built-in default assumptions, so
no ROI figure appears unless the user supplies every input.
"""

from .calculator import LABEL, RoiInputs, compute_roi

__all__ = ["LABEL", "RoiInputs", "compute_roi"]
