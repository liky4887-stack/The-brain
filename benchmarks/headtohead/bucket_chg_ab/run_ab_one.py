"""One paired-arm run. args: SEED ARM(flat|state). Product code unchanged except the opt-in module constant BUCKET_CHG_MODEL.
Margin 0.15 (product default), 30 s budget (bucket 24 s, sequencing 6 s), linking-M left at the code default (v1)."""
import sys, json, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
from brain_core.rolling import two_level as T
seed, arm = int(sys.argv[1]), sys.argv[2]
rec = json.loads(Path(__file__).with_name("digests_121_130.json").read_text())["digests"][str(seed)]
p = run_one.make_instance("S", seed)
assert gen_instances.digest(p) == rec, "digest differs from the pre-recorded one"
T.BUCKET_CHG_MODEL = arm
t0 = time.monotonic()
plan = T.solve_window(p.factory, p.params.horizon_start, p.params.days, p.day_capacity_minutes, bucket_time_s=24.0, seq_time_s=6.0)
wall = time.monotonic() - t0
probs, k = T.validate_window_plan(p.factory, plan, p.day_capacity_minutes)
# "late lots" definition, fixed before any run: a demand line is late when the cumulative
# quantity produced for its SKU by the end of its due day (no opening stock, as in the harness) is
# below the cumulative demand of that SKU up to and including this line (FIFO by due day).
late_lines = 0
by_sku = {}
for d in sorted(p.factory.demands, key=lambda d: (d.item, d.due)):
    by_sku.setdefault(d.item, []).append(d)
for sk, ds in by_sku.items():
    cum = 0.0
    for d in ds:
        cum += d.quantity
        dd = T.due_day(d.due, p.params.horizon_start)
        made = sum(a.qty for a in plan.assignments if a.sku == sk and a.day <= dd)
        if made < cum - 1e-6:
            late_lines += 1
row = dict(seed=seed, arm=arm, linking_m=T.linking_m_version(), digest=rec, wall_s=wall, valid=not probs, validator_problems=probs[:5],
           seq_status=plan.seq_status, backlog_unit_days=k["backlog_unit_days"], proxy_cost=k["proxy_cost"], setups=k["setups"],
           repair_moves=plan.kpis.get("repair_moves"), late_demand_lines=late_lines, n_lots=len(plan.assignments), label="spec rev 3 decisive seed, SYNTHETIC")
print(json.dumps(row))
