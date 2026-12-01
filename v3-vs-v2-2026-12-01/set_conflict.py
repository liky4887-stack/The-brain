import os, sys, json
os.environ["BRAIN_LINKING_M"] = "v3"
sys.path.insert(0, "/tmp/wm/packages/brain-core"); sys.path.insert(0, "/tmp/bench/harness"); sys.path.insert(0, "/tmp/wm/bench/public-2026-12-01-tablets-bucket")
import bucket_run  # noqa (load_tables only)
import tablets_set_adapter as tsa, tablets_set_adapter_f6 as tsa6
from brain_core.rolling.two_level import build_bucket_mip, DEFAULT_WEIGHTS
t = bucket_run.load_tables("/tmp/tablets/data.xlsx"); out = {}
for inst in ("SET1","SET2","SET3","SET4","SET5"):
    try: fac, info = tsa.build_multi(t, inst); ad = "5c28af7"; kw = {}
    except Exception:
        try: fac, info = tsa6.build_multi(t, inst); ad = "5314b8f"; kw = dict(cap_min_by_line=info.get("cap_min_by_line"), bom_lead_days=1)
        except Exception as e: out[inst] = f"not buildable through harness: {type(e).__name__}"; continue
    try:
        build_bucket_mip(fac, info["horizon_start"], 5, info["cap_min_per_period"], 0.15, weights=DEFAULT_WEIGHTS, link_bom=True, **kw)
        out[inst] = f"BUILT under v3 with link_bom (unexpected) adapter {ad}"
    except Exception as e: out[inst] = f"adapter {ad}: {type(e).__name__}: {str(e)[:120]}"
    print(inst, out[inst], flush=True)
json.dump(out, open("results/set_flag_conflict.json","w"), indent=1)
