"""Spec B: one DIAGNOSTIC run, args: SEED ARM(v1|v2). Env var BRAIN_LINKING_M is set by the parent. Margin 0.15 (product default), 30 s budget."""
import sys, json, os, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
from brain_core.rolling import two_level as T
seed, arm = int(sys.argv[1]), sys.argv[2]
rec = json.loads((Path(__file__).with_name("new_seed_digests.json")).read_text())["digests"][str(seed)]
p = run_one.make_instance("S", seed)
assert gen_instances.digest(p) == rec, "digest differs from the pre-recorded one"
assert T.linking_m_version() == arm
t0 = time.monotonic()
plan = T.solve_window(p.factory, p.params.horizon_start, p.params.days, p.day_capacity_minutes, bucket_time_s=24.0, seq_time_s=6.0)
wall = time.monotonic() - t0
probs, k = T.validate_window_plan(p.factory, plan, p.day_capacity_minutes)
row = dict(seed=seed, arm=arm, linking_m=T.linking_m_version(), digest=rec, wall_s=wall, valid=not probs, validator_problems=probs[:5], seq_status=plan.seq_status,
           backlog_unit_days=k["backlog_unit_days"], proxy_cost=k["proxy_cost"], setups=k["setups"], repair_moves=plan.kpis.get("repair_moves"), label="DIAGNOSTIC, unpinned new seed")
print(json.dumps(row))
