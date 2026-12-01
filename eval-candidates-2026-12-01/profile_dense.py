"""Task 1 follow-up: dense-day probe. Chunks constructed directly to
reach the known heavy regime (~130+ chunks/line-day); a timing probe
of model CONSTRUCTION cost scaling, not a correctness case."""
import cProfile
import math
import pstats
import sys
import time

sys.path.insert(0, "/tmp/wm/packages/brain-core")

from brain_core.rolling.two_level import _build_day_model, _sku_data  # noqa: E402
from brain_core.synthetic import FnbParams, generate_fnb_factory  # noqa: E402

p = generate_fnb_factory(FnbParams(seed=7, n_lines=4, n_skus=80,
                                   days=3, active_fraction=0.9,
                                   utilization=0.6, n_raw_materials=10,
                                   families=("DAIRY", "BAKERY", "SAUCE")))
sku = _sku_data(p.factory)
# reuse real SKUs/states; 150 chunks sized to fit one line-day
cap = p.day_capacity_minutes
names = sorted(sku)
rate = min(sku[n][0] for n in names)
for n_chunks in (50, 100, 150, 200):
    per_sku = max(1, n_chunks // min(40, len(names)))
    use = names[:min(40, len(names))]
    q = (0.5 * cap * rate) / (per_sku * len(use))
    chunks = [(f"{s}#{i}", q) for s in use
              for i in range(per_sku)][:n_chunks]
    prod = {n: math.ceil(q2 / sku[n.split("#")[0]][0] - 1e-9)
            for n, q2 in chunks}
    state = {n: sku[n.split("#")[0]][2] for n, q2 in chunks}
    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()
    built, problems = _build_day_model(p.factory, chunks, 0, cap, sku,
                                       prod, state, None, None,
                                       frozenset(), None)
    pr.disable()
    wall = time.perf_counter() - t0
    fn = f"/tmp/eval/profile_dense_{n_chunks}.txt"
    with open(fn, "w") as fh:
        fh.write(f"wall_s {wall:.3f} chunks {n_chunks}\n")
        st = pstats.Stats(pr, stream=fh)
        st.sort_stats("tottime").print_stats(12)
    print(f"chunks {n_chunks}: build wall {wall:.3f}s "
          f"problems {len(problems)}", flush=True)
