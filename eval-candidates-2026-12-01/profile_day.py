"""Task 1 follow-up: profile the dense-day CP-SAT path (Python model
construction vs native solve), the known heavy case at scale."""
import cProfile
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, "/tmp/wm/packages/brain-core")

from brain_core.rolling import solve_buckets  # noqa: E402
from brain_core.rolling.two_level import (_build_day_model, _sku_data,  # noqa: E402
                                          chunk_lots, solve_day_exact)

p = generate = None
from brain_core.synthetic import FnbParams, generate_fnb_factory  # noqa: E402

p = generate_fnb_factory(FnbParams(seed=7, n_lines=4, n_skus=80,
                                   days=3, active_fraction=0.9,
                                   utilization=0.6, n_raw_materials=10,
                                   families=("DAIRY", "BAKERY", "SAUCE")))
bucket = solve_buckets(p.factory, p.params.horizon_start, p.params.days,
                       p.day_capacity_minutes, 0.15, time_limit_s=45)
sku = _sku_data(p.factory)
lots = chunk_lots(sku, {(s, t): q for (s, t, l), q in bucket.qty.items()},
                  p.day_capacity_minutes)
dense_day = max(lots, key=lambda t: len(lots[t]))
chunks = lots[dense_day]
print(f"densest day {dense_day}: {len(chunks)} chunks", flush=True)

import math
prod = {n: math.ceil(q / sku[n.split("#")[0]][0] - 1e-9) for n, q in chunks}
state = {n: sku[n.split("#")[0]][2] for n, q in chunks}

pr = cProfile.Profile()
t0 = time.perf_counter()
pr.enable()
built, problems = _build_day_model(p.factory, chunks, dense_day,
                                   p.day_capacity_minutes, sku, prod,
                                   state, None, None, frozenset(), None)
pr.disable()
wall = time.perf_counter() - t0
with open("/tmp/eval/profile_day_build.txt", "w") as fh:
    fh.write(f"wall_s {wall:.3f} chunks {len(chunks)}\n")
    st = pstats.Stats(pr, stream=fh)
    st.sort_stats("tottime").print_stats(20)
print(f"day build: wall {wall:.3f}s problems {len(problems)}", flush=True)

pr2 = cProfile.Profile()
t0 = time.perf_counter()
pr2.enable()
asg, probs = solve_day_exact(p.factory, chunks, dense_day,
                             p.day_capacity_minutes, time_limit_s=20.0,
                             max_limit_s=30.0)
pr2.disable()
wall2 = time.perf_counter() - t0
with open("/tmp/eval/profile_day_solve.txt", "w") as fh:
    fh.write(f"wall_s {wall2:.3f} chunks {len(chunks)}\n")
    st = pstats.Stats(pr2, stream=fh)
    st.sort_stats("tottime").print_stats(20)
print(f"day solve: wall {wall2:.3f}s asg {len(asg)} probs {len(probs)}",
      flush=True)
