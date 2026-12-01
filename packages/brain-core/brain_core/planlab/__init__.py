"""Plan lab: explanation, scenario runner, independent replay, reproducibility.

Additive layer over the existing engine. It calls solve_window and
validate_window_plan exactly as they are and never changes a solver, model,
weight default, limit or tolerance. All demo data here is SYNTHETIC.
"""

from .explain import explain_full, explain_structured, late_causes, most_loaded, runner_ups
from .replay import crosscheck, replay_plan
from .repro import plan_hash
from .runner import ScenarioSpec, render_markdown, run_scenarios

__all__ = ["ScenarioSpec", "crosscheck", "explain_full", "explain_structured", "late_causes", "most_loaded", "plan_hash",
           "render_markdown", "replay_plan", "run_scenarios", "runner_ups"]
