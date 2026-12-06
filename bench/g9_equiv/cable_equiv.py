"""G9 equivalence D2 (cable S&OP). python cable_equiv.py DATA.xlsx OUT.json TIME_LIMIT_S
Runs the ORIGINAL cable runner (unmodified copy) with the Factory routed through the own
master-data layer, then compares with the RECORDED row ref/cable_run_conservative.json.
Reference logic is not recomputed. Differences are written as found."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "packages", "brain-core"))
sys.path.insert(0, HERE)
import cable_sop_adapter as ca  # noqa: E402
import cable_sop_run as cr  # noqa: E402
import viastore  # noqa: E402

_orig = ca.build


def build_via_store(T):
    fac, info = _orig(T)
    return viastore.roundtrip(fac), info


ca.build = build_via_store
data, out, tl = sys.argv[1], sys.argv[2], sys.argv[3]
cr.main(data, out + ".raw.json", float(tl))
new = json.load(open(out + ".raw.json"))
ref = json.load(open(os.path.join(HERE, "ref", "cable_run_conservative.json")))
diffs = []
if round(new["backlog_units_carried_at_end"]) != round(ref["backlog_units_carried_at_end"]):
    diffs.append(f"backlog_units_carried_at_end: recorded {ref['backlog_units_carried_at_end']}, measured {new['backlog_units_carried_at_end']}")
if new["lots_nonzero"] != ref["lots_nonzero"]:
    diffs.append(f"lots_nonzero: recorded {ref['lots_nonzero']}, measured {new['lots_nonzero']}")
rs = [w["status"] for w in ref["windows"]]
ns = [w["status"] for w in new["windows"]]
if rs != ns:
    diffs.append(f"window statuses: recorded {rs}, measured {ns}")
obj = [(w["start"], r["objective"], w["objective"]) for w, r in zip(new["windows"], ref["windows"]) if w["objective"] != r["objective"]]
if obj:
    diffs.append(f"window objectives differ (start, recorded, measured): {obj}")
if new["checker"].get("problems") or new["checker"].get("cells_over_regular_plus_overtime"):
    diffs.append("independent checker reports problems: " + json.dumps(new["checker"], default=str)[:400])
c = viastore.LAST
if not (c.get("C1_factory_equal") and c.get("C2_findings_equal")):
    diffs.append("C1/C2 failed: " + json.dumps(c))
c4 = new["linking_m"] == ref["linking_m"] and new["window_days"] == ref["window_days"] and new["freeze_days"] == ref["freeze_days"] and new["time_limit_s"] == ref["time_limit_s"]
if not c4:
    diffs.append("C4: M version or class differs from the recorded row")
res = {"dataset": "cable S&OP", "verdict": "PASS" if not diffs else "FAIL", "differences_vs_recorded": diffs,
       "viastore": c, "recorded": {k: ref[k] for k in ("backlog_units_carried_at_end", "lots_nonzero", "git_head", "machine", "wall_s")},
       "measured": {k: new[k] for k in ("backlog_units_carried_at_end", "lots_nonzero", "git_head", "machine", "wall_s")},
       "xlsx_sha256": new["xlsx_sha256"]}
json.dump(res, open(out, "w"), indent=1, default=str)
print("EQUIV", json.dumps(res, default=str))
