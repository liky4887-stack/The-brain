"""Task 1 follow-up: profile at scale, split into stages so Python-side
model building is measured separately from native solver time."""
import cProfile
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, "/tmp/wm/packages/brain-core")

from brain_core.rolling import solve_buckets  # noqa: E402
from brain_core.rolling.two_level import _sku_data, chunk_lots  # noqa: E402
from brain_core.synthetic import FnbParams, generate_fnb_factory  # noqa: E402

p = generate_fnb_factory(FnbParams(seed=23, n_lines=8, n_skus=120,
                                   days=5, active_fraction=0.85,
                                   utilization=0.7, n_raw_materials=12,
                                   families=("DAIRY", "BAKERY",
                                             "SAUCE")))


def stage_bucket():
    return solve_buckets(p.factory, p.params.horizon_start,
                         p.params.days, p.day_capacity_minutes, 0.15,
                         time_limit_s=60)


def stage_chunk():
    b = stage_bucket_cached
    sku = _sku_data(p.factory)
    return chunk_lots(sku, {(s, t): q for (s, t, l), q in b.qty.items()},
                      p.day_capacity_minutes)


pr = cProfile.Profile()
t0 = time.perf_counter()
pr.enable()
bucket = stage_bucket()
pr.disable()
wall = time.perf_counter() - t0
stage_bucket_cached = bucket
with open("/tmp/eval/profile_big_bucket.txt", "w") as fh:
    fh.write(f"wall_s {wall:.3f}\n")
    fh.write(f"bucket_status {bucket.status}\n")
    st = pstats.Stats(pr, stream=fh)
    st.sort_stats("tottime").print_stats(20)
print(f"bucket: wall {wall:.3f}s status {bucket.status}")

pr2 = cProfile.Profile()
t0 = time.perf_counter()
pr2.enable()
lots = stage_chunk()
pr2.disable()
wall2 = time.perf_counter() - t0
n_chunks = sum(len(v) for v in lots.values())
with open("/tmp/eval/profile_big_chunk.txt", "w") as fh:
    fh.write(f"wall_s {wall2:.3f}\n")
    fh.write(f"chunks {n_chunks}\n")
    st = pstats.Stats(pr2, stream=fh)
    st.sort_stats("tottime").print_stats(20)
print(f"chunk: wall {wall2:.3f}s chunks {n_chunks}")
